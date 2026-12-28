#!/usr/bin/env python3
"""Inspect and selectively extract Android LP partitions from a sparse super image."""

from __future__ import annotations

import argparse
import bisect
import json
import struct
from dataclasses import dataclass
from pathlib import Path

SPARSE_MAGIC = 0xED26FF3A
CHUNK_RAW = 0xCAC1
CHUNK_FILL = 0xCAC2
CHUNK_ZERO = 0xCAC3


@dataclass(frozen=True)
class Chunk:
    out_start: int
    out_end: int
    chunk_type: int
    data_offset: int
    fill: bytes | None = None


class SparseImage:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.handle = path.open("rb")
        header = self.handle.read(28)
        if len(header) != 28:
            raise ValueError("truncated sparse header")
        (
            magic,
            major,
            minor,
            file_header_size,
            chunk_header_size,
            block_size,
            total_blocks,
            total_chunks,
            checksum,
        ) = struct.unpack("<I4H4I", header)
        if magic != SPARSE_MAGIC:
            raise ValueError(f"not an Android sparse image: 0x{magic:08x}")
        if major != 1 or file_header_size != 28 or chunk_header_size != 12:
            raise ValueError("unsupported Android sparse image version")

        self.block_size = block_size
        self.raw_size = total_blocks * block_size
        self.chunks: list[Chunk] = []
        self.starts: list[int] = []
        self.handle.seek(file_header_size)
        out_pos = 0
        for _ in range(total_chunks):
            raw_chunk_header = self.handle.read(12)
            if len(raw_chunk_header) != 12:
                raise ValueError("truncated sparse chunk header")
            chunk_type, reserved, block_count, total_size = struct.unpack(
                "<2H2I", raw_chunk_header
            )
            if reserved != 0:
                raise ValueError(f"invalid sparse chunk reserved field: {reserved}")
            data_offset = self.handle.tell()
            output_size = block_count * block_size
            fill = None
            if chunk_type == CHUNK_FILL:
                fill = self.handle.read(4)
                if len(fill) != 4:
                    raise ValueError("truncated sparse fill value")
            elif chunk_type not in (CHUNK_RAW, CHUNK_ZERO):
                raise ValueError(f"unsupported sparse chunk type: 0x{chunk_type:08x}")

            self.chunks.append(
                Chunk(
                    out_start=out_pos,
                    out_end=out_pos + output_size,
                    chunk_type=chunk_type,
                    data_offset=data_offset,
                    fill=fill,
                )
            )
            self.starts.append(out_pos)
            out_pos += output_size
            self.handle.seek(data_offset + total_size - 12)

        if out_pos != self.raw_size:
            raise ValueError(
                f"sparse output mismatch: indexed {out_pos}, header {self.raw_size}"
            )

    def close(self) -> None:
        self.handle.close()

    def read(self, offset: int, size: int) -> bytes:
        if offset < 0 or size < 0 or offset + size > self.raw_size:
            raise ValueError(f"read outside sparse image: {offset}+{size}")
        result = bytearray()
        cursor = offset
        remaining = size
        while remaining:
            index = bisect.bisect_right(self.starts, cursor) - 1
            if index < 0 or index >= len(self.chunks):
                raise ValueError(f"no sparse chunk indexes offset {cursor}")
            chunk = self.chunks[index]
            if cursor >= chunk.out_end:
                raise ValueError(f"sparse index gap at offset {cursor}")
            within = cursor - chunk.out_start
            take = min(remaining, chunk.out_end - cursor)
            if chunk.chunk_type == CHUNK_RAW:
                self.handle.seek(chunk.data_offset + within)
                piece = self.handle.read(take)
                if len(piece) != take:
                    raise ValueError("truncated sparse raw chunk")
                result.extend(piece)
            elif chunk.chunk_type == CHUNK_FILL:
                assert chunk.fill is not None
                repeated = (chunk.fill * ((within + take + 3) // 4 + 1))[
                    within % 4 : within % 4 + take
                ]
                result.extend(repeated)
            else:
                result.extend(b"\0" * take)
            cursor += take
            remaining -= take
        return bytes(result)

    def copy_range(self, offset: int, size: int, output) -> None:
        remaining = size
        cursor = offset
        step = 8 * 1024 * 1024
        while remaining:
            take = min(remaining, step)
            output.write(self.read(cursor, take))
            cursor += take
            remaining -= take


@dataclass(frozen=True)
class Partition:
    name: str
    attributes: int
    first_extent: int
    extent_count: int
    group_index: int
    size_bytes: int


@dataclass(frozen=True)
class Extent:
    sector_count: int
    target_type: int
    target_data: int
    target_source: int

    @property
    def size_bytes(self) -> int:
        return self.sector_count * 512


class LpMetadata:
    def __init__(self, sparse: SparseImage) -> None:
        metadata_offset = 12288
        header = sparse.read(metadata_offset, 256)
        magic, major, minor, header_size = struct.unpack_from("<IHHI", header, 0)
        if magic != 0x414C5030:
            raise ValueError(f"invalid LP metadata magic: 0x{magic:08x}")

        base = metadata_offset + header_size
        tables = [
            struct.unpack_from("<III", header, 80 + index * 12)
            for index in range(4)
        ]
        partition_table, extent_table, group_table, block_device_table = tables
        partition_data = sparse.read(
            base + partition_table[0], partition_table[1] * partition_table[2]
        )
        extent_data = sparse.read(
            base + extent_table[0], extent_table[1] * extent_table[2]
        )

        self.extents = [
            Extent(*struct.unpack_from("<QIQI", extent_data, index * extent_table[2]))
            for index in range(extent_table[1])
        ]
        self.partitions: dict[str, Partition] = {}
        for index in range(partition_table[1]):
            entry = partition_data[
                index * partition_table[2] : (index + 1) * partition_table[2]
            ]
            name = entry[:36].split(b"\0", 1)[0].decode("utf-8", "replace")
            attributes, first_extent, extent_count, group_index = struct.unpack_from(
                "<IIII", entry, 36
            )
            size_bytes = sum(
                self.extents[extent_index].size_bytes
                for extent_index in range(first_extent, first_extent + extent_count)
            )
            self.partitions[name] = Partition(
                name=name,
                attributes=attributes,
                first_extent=first_extent,
                extent_count=extent_count,
                group_index=group_index,
                size_bytes=size_bytes,
            )

        self.info = {
            "metadata_major": major,
            "metadata_minor": minor,
            "partition_count": partition_table[1],
            "extent_count": extent_table[1],
            "group_count": group_table[1],
            "block_device_count": block_device_table[1],
        }

    def extract(self, sparse: SparseImage, partition: Partition, output_path: Path) -> None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("wb") as output:
            for extent_index in range(
                partition.first_extent, partition.first_extent + partition.extent_count
            ):
                extent = self.extents[extent_index]
                if extent.target_type == 0:
                    sparse.copy_range(
                        extent.target_data * 512, extent.size_bytes, output
                    )
                elif extent.target_type == 1:
                    remaining = extent.size_bytes
                    zero_block = b"\0" * (8 * 1024 * 1024)
                    while remaining:
                        take = min(remaining, len(zero_block))
                        output.write(zero_block[:take])
                        remaining -= take
                else:
                    raise ValueError(
                        f"unsupported LP target type {extent.target_type} in {partition.name}"
                    )
        actual_size = output_path.stat().st_size
        if actual_size != partition.size_bytes:
            raise ValueError(
                f"extracted {partition.name} size mismatch: {actual_size} != {partition.size_bytes}"
            )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("super_image", type=Path)
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("partitions", nargs="*")
    args = parser.parse_args()

    sparse = SparseImage(args.super_image)
    try:
        metadata = LpMetadata(sparse)
        listing = [
            {
                "name": partition.name,
                "size_bytes": partition.size_bytes,
                "extent_count": partition.extent_count,
                "group_index": partition.group_index,
                "attributes": f"0x{partition.attributes:08x}",
            }
            for partition in metadata.partitions.values()
        ]
        print(
            json.dumps(
                {
                    "sparse": {
                        "raw_size": sparse.raw_size,
                        "block_size": sparse.block_size,
                        "chunk_count": len(sparse.chunks),
                    },
                    "metadata": metadata.info,
                    "partitions": listing,
                },
                indent=2,
            )
        )
        if args.partitions:
            if args.output_dir is None:
                raise SystemExit("--output-dir is required when extracting partitions")
            for name in args.partitions:
                partition = metadata.partitions.get(name)
                if partition is None:
                    raise SystemExit(f"partition not found: {name}")
                target = args.output_dir / f"{name}.img"
                metadata.extract(sparse, partition, target)
                print(f"extracted {name}: {partition.size_bytes} bytes -> {target}")
    finally:
        sparse.close()


if __name__ == "__main__":
    main()
