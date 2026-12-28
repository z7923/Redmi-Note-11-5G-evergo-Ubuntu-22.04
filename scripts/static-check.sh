#!/usr/bin/env bash
# Static checks for patch 0001 + wrappers. No build, no device.
set -u
FAIL=0
check() { if eval "$2"; then echo "OK   $1"; else echo "FAIL $1"; FAIL=1; fi; }

SRC="${1:-work/evergo-distro-builder}"
check "build.sh syntax"        "bash -n $SRC/build.sh"
check "distro-common syntax"   "bash -n $SRC/scripts/distro-common.sh"
check "distro-ubuntu syntax"   "bash -n $SRC/scripts/distro-ubuntu.sh"
check "jammy mapping present"    "grep -q 'SUITE=jammy' $SRC/scripts/distro-common.sh"
check "PANEL has no default"   "! grep -q 'PANEL:-k16a' $SRC/build.sh"
check "snapd not masked"       "! grep -q 'snapd.service snapd.socket' $SRC/build.sh"
check "artifact naming"        "grep -q 'ARTIFACT_PREFIX' $SRC/build.sh"
# Parameter validation must refuse bad input before doing any work.
if ( cd "$SRC" && PANEL='' ./build.sh >/dev/null 2>&1 ); then
  rc=0
else
  rc=$?
fi
if [ "$rc" = 2 ]; then
  echo "OK   empty PANEL refused"
else
  echo "FAIL empty PANEL refused"; FAIL=1
fi
if ( cd "$SRC" && PANEL=k16a_36_02_0a_vdo,lcm UBUNTU_VERSION=24.04 ./build.sh >/dev/null 2>&1 ); then
  rc=0
else
  rc=$?
fi
if [ "$rc" = 2 ]; then
  echo "OK   bad UBUNTU_VERSION refused"
else
  echo "FAIL bad UBUNTU_VERSION refused"; FAIL=1
fi
exit $FAIL
