# Evergo P-series diagnostic helpers

These files are extracted from the P-series boot diagnostics and are not part
of the production Ubuntu image. They document the exact helpers used to keep
the boot chain observable on the MT6833P device.

- `evergo_wrapper.c`: static PID-1 wrapper that mounts pseudo filesystems and
  executes `/init.sh` from the hybrid ramdisk.
- `evergo_wait_udev.c`: static busy-wait for `/sys/class/block/sdc58/dev`,
  avoiding the broken sleep/nanosleep wake path.
- `evergo_wait_udc.c`: static busy-wait for `/sys/class/udc/musb-hdrc` before
  configfs gadget setup.
- `evergo_ns_supervisor.c`: PID-namespace supervisor for Android first-stage
  diagnostics and USB ACM kmsg streaming.
- `evergo_kmsg_capture.c` and `evergo_panic_later.c`: earlier capture/checkpoint
  helpers retained for forensic reproducibility.

The helpers were compiled as freestanding AArch64 static ELFs with Clang and
`-nostdlib -static -Os -fuse-ld=lld`.
