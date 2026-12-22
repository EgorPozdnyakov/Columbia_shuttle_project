from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from PIL import Image
import json

out = Path('.varkt_revision/formulas2')
out.mkdir(exist_ok=True)
plt.rcParams['mathtext.fontset'] = 'dejavuserif'
eq = {
    'state': (r'\mathbf{z}(t)=(x(t),y(t),V_x(t),V_y(t),m(t))', '#50677D'),
    'recover': (r'\mathbf{F}_{\mathrm{тяги}}=m\mathbf{a}-\mathbf{F}_{\mathrm{тяж}}-\mathbf{F}_{\mathrm{сопр}}-\mathbf{F}_{\mathrm{под}}', '#10253C'),
    'k1': (r'k_1=f(t,\mathbf{z})', '#10253C'),
    'k2': (r'k_2=f\left(t+\frac{\Delta t}{2},\mathbf{z}+\frac{\Delta t}{2}k_1\right)', '#10253C'),
    'k3': (r'k_3=f\left(t+\frac{\Delta t}{2},\mathbf{z}+\frac{\Delta t}{2}k_2\right)', '#10253C'),
    'k4': (r'k_4=f(t+\Delta t,\mathbf{z}+\Delta t\,k_3)', '#10253C'),
    'rk4': (r'\mathbf{z}_{n+1}=\mathbf{z}_n+\frac{\Delta t}{6}(k_1+2k_2+2k_3+k_4)', '#FFFFFF'),
}
meta = {}
for key, (expr, color) in eq.items():
    fig = plt.figure(figsize=(0.01,0.01),dpi=240)
    fig.patch.set_alpha(0)
    txt = fig.text(0,0,'$'+expr+'$',fontsize=28,color=color)
    fig.canvas.draw()
    b = txt.get_window_extent(fig.canvas.get_renderer())
    fig.set_size_inches((b.width+14)/240,(b.height+14)/240)
    txt.set_position((7/(b.width+14),(7-b.y0)/(b.height+14)))
    target=out/(key+'.png')
    fig.savefig(target,dpi=240,transparent=True,pad_inches=0)
    plt.close(fig)
    with Image.open(target) as im: meta[key]={'file':str(target),'width':im.width,'height':im.height,'latex':expr}
(out/'meta.json').write_text(json.dumps(meta,ensure_ascii=False),encoding='utf-8')
with Image.open('.varkt_revision/image(2).webp') as im:
    print('Screenshot dimensions:',im.size)
    im.convert('RGB').save(out/'screenshot.png')
