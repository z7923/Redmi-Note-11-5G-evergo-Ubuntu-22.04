# P-series verification protocol

Every following boot-test round must record all of the following before a
conclusion is written:

1. **Artifact identity**
   - Record boot image size and SHA256.
   - Parse the boot header v2: kernel/ramdisk/DTB sizes, addresses, cmdline,
     page size, and OS version.
   - Keep the exact patched DTB and source diff with the artifact.

2. **Ramdisk static audit**
   - List CPIO entries and verify executable bits.
   - Compare every `$TOOLS/*`, `/evergo-tools/bin/*`, and `/system/bin/*`
     command in `init.sh` against real ramdisk entries.
   - Treat optional helpers explicitly; never allow a required command to fail
     silently because a BusyBox symlink is absent.
   - Check the init script is byte-identical to the source injected into the
     archive.

3. **Single-variable change**
   - Record the previous image SHA and the exact change in this image.
   - Do not combine an unverified kernel change, DTB change, and ramdisk change
     in the same diagnostic round unless each combination has a separate
     outcome flag.

4. **Flash and slot identity**
   - Query and store `current-slot` and `slot-count`.
   - Flash both `boot_a` and `boot_b` during diagnostics so stale-slot results
     cannot be mistaken for image behavior.
   - Confirm every `Sending`, `Writing`, and `Finished` fastboot line.

5. **Outcome classification**
   - Monitor for at least 45 seconds after reboot.
   - Classify exactly one outcome:
     - Android ADB device or recovery became visible.
     - Fastboot returned; record the elapsed time.
     - No USB state returned; label panic/hang and verify with a known panic
       control if necessary.

6. **Evidence collection on fallback or hang**
   - Restore TWRP to `boot_a`, reboot recovery, restart the local ADB server,
     and wait for recovery state.
   - Pull pstore entries if present.
   - Pull the diagnostic checkpoint (`countrycode` final 64 KiB) and verify
     whether it contains a fresh trace with an end marker.
   - Record whether the checkpoint is unchanged, truncated, or complete.

7. **Restore and hygiene**
   - Restore stock `boot_b` after diagnostics.
   - Restore `countrycode` to its saved all-zero image after diagnostics.
   - Keep artifacts, logs, checkpoints, and hashes in the matching
     `artifacts/` and `private/` directories.

8. **No unsupported claims**
   - A hang, fallback, panic, or boot header check is diagnostic evidence, not
     Ubuntu boot acceptance.
