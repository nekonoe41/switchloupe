import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().with_name("switchloupe.pyz")))
from community import main
raise SystemExit(main())
