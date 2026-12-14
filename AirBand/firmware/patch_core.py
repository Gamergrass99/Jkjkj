"""Run once on a dedicated copy of the Seeed 1.1.13 core before compilation."""
import sys
from pathlib import Path
f=Path(sys.argv[1])/'variants/Seeed_XIAO_nRF52840_Sense/variant.cpp'
s=f.read_text()
old='digitalWrite(VBAT_ENABLE, HIGH);'
if s.count(old)!=1: raise SystemExit('Unexpected or already modified variant')
f.write_text(s.replace(old,'digitalWrite(VBAT_ENABLE, LOW);'))
