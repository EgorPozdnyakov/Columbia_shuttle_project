from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from PIL import Image
import json
out=Path('.varkt_revision/formulas3')
out.mkdir(exist_ok=True)
plt.rcParams['mathtext.fontset']='dejavuserif'
eq={
 'radius':(r'r=\sqrt{x^2+y^2}', '#2266A8'),
 'h':(r'h=r-R_{\mathrm{К}}', '#2266A8'),
 'planetRadius':(r'R_{\mathrm{К}}=600\,000\;\mathrm{м}', '#10253C'),
 'density':(r'\rho(h)=\rho_0\exp(-h/H),\quad h<70\;\mathrm{км}', '#10253C'),
 'drag':(r'F_{\mathrm{сопр}}=\frac{\rho V^2}{2}\,C_{\mathrm{сопр}}S', '#10253C'),
 'dm':(r'\frac{dm}{dt}=-\sum_i\dot{m}_i', '#10253C'),
}
meta={}
for key,(expr,color) in eq.items():
 fig=plt.figure(figsize=(0.01,0.01),dpi=240);fig.patch.set_alpha(0)
 txt=fig.text(0,0,'$'+expr+'$',fontsize=28,color=color);fig.canvas.draw()
 b=txt.get_window_extent(fig.canvas.get_renderer());fig.set_size_inches((b.width+14)/240,(b.height+14)/240)
 txt.set_position((7/(b.width+14),(7-b.y0)/(b.height+14)))
 target=out/(key+'.png');fig.savefig(target,dpi=240,transparent=True,pad_inches=0);plt.close(fig)
 with Image.open(target) as im:meta[key]={'file':str(target),'width':im.width,'height':im.height,'latex':expr}
(out/'meta.json').write_text(json.dumps(meta,ensure_ascii=False),encoding='utf-8')
