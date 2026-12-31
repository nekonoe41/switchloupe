import sys
if not (3,10) <= sys.version_info < (4,):
    sys.exit("SwitchLoupe requires Python 3.10+ (3.x) with zlib.")
from community import main
raise SystemExit(main())
