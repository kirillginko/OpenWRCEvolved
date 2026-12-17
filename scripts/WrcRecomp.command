#!/bin/bash
# Opened in Terminal when WrcRecomp.app starts from Finder (Contents/Resources/support).
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
WRC_TERMINAL=1 "$here/../../MacOS/WrcRecomp"
status=$?
if ((status)); then
    printf '\nWRC: Rally Evolved Recomp stopped with exit code %s. Press Return to close this window.' "$status"
    read -r _
fi
exit "$status"
