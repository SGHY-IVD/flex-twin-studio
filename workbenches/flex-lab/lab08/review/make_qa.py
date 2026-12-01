"""Add camera controls to a throwaway copy of the shipped minified R07 only."""
from pathlib import Path
import re
D=Path(__file__).resolve().parent
source=(D.parents[1]/'lab07/output/Flex_Lab_R07.html').read_text()
hook=(D/'hook.js').read_text()
names={'root':'Zt','sceneBounds':'Hu','world':'ji','cam':'gt','assembly':'Ct','renderer':'Xt','fly':'ln'}
hook=re.sub(r'\b('+ '|'.join(names)+r')\b',lambda m:names[m[0]],hook)
marker='window.flexReview={'
assert source.count(marker)==1
(D/'R07.review.html').write_text(source.replace(marker,hook+marker))
