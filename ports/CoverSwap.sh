#!/bin/bash
# Tools > CoverSwap: opens the app (screen + controller).
# Goes in /userdata/roms/tools/; the app itself lives in /userdata/system/coverswap/ (see README.md).
cd /userdata/system/coverswap || exit 1
python3 coverswap.py > saida.log 2>&1
