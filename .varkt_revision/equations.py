from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.mathtext import math_to_image
from matplotlib.font_manager import FontProperties
import json
from PIL import Image
out=Path('.varkt_revision/formulas')
out.mkdir(parents=True,exist_ok=True)
plt.rcParams['mathtext.fontset']='dejavuserif'
eq={
'newton':(r'\displaystyle m\mathbf{a}=\mathbf{F}_{\mathrm{тяж}}+\mathbf{F}_{\mathrm{тяги}}+\mathbf{F}_{\mathrm{сопр}}+\mathbf{F}_{\mathrm{под}}', '#2266A8'),
'gravity':(r'F_{\mathrm{тяж}}=\frac{\mu_{\mathrm{К}}m}{r^2}', '#10253C'),
'thrust':(r'F_{\mathrm{тяги},i}=I_{\mathrm{уд},i}\,g_{\mathrm{ст}}\,\dot{m}_i', '#10253C'),
'density':(r'\rho(h)=\rho_0 e^{-h/H}', '#10253C'),
'aero':(r'q=\frac{\rho V^2}{2},\quad F_{\mathrm{сопр}}=qC_{\mathrm{сопр}}S,\quad F_{\mathrm{под}}=qC_{\mathrm{под}}S', '#10253C'),
'state':(r'\mathbf{z}=(x,y,V_x,V_y,m)', '#50677D'),
'dx':(r'\frac{dx}{dt}=V_x', '#10253C'),
'dy':(r'\frac{dy}{dt}=V_y', '#10253C'),
'dvx':(r'\frac{dV_x}{dt}=\frac{F_{\mathrm{тяги},x}+F_{\mathrm{сопр},x}+F_{\mathrm{под},x}}{m}-\frac{\mu_{\mathrm{К}}x}{r^3}', '#10253C'),
'dvy':(r'\frac{dV_y}{dt}=\frac{F_{\mathrm{тяги},y}+F_{\mathrm{сопр},y}+F_{\mathrm{под},y}}{m}-\frac{\mu_{\mathrm{К}}y}{r^3}', '#10253C'),
'dm':(r'\frac{dm}{dt}=-\sum_i\frac{F_i}{I_{\mathrm{уд},i}\,g_{\mathrm{ст}}}', '#10253C'),
'sep':(r'm_{\mathrm{после}}=m_{\mathrm{до}}-m_{\mathrm{отд}}', '#2266A8'),
'step':(r'\Delta t=0{,}2\;\mathrm{с}', '#50677D'),
'k1':(r'k_1', '#FFFFFF'),
'k2':(r'k_2', '#FFFFFF'),
'k3':(r'k_3', '#FFFFFF'),
'k4':(r'k_4', '#FFFFFF'),
'f1':(r'f(t,\mathbf{z})', '#10253C'),
'f2':(r'f\left(t+\frac{\Delta t}{2},\mathbf{z}+\frac{\Delta t}{2}k_1\right)', '#10253C'),
'f3':(r'f\left(t+\frac{\Delta t}{2},\mathbf{z}+\frac{\Delta t}{2}k_2\right)', '#10253C'),
'f4':(r'f(t+\Delta t,\mathbf{z}+\Delta t\,k_3)', '#10253C'),
'rk4':(r'\mathbf{z}_{n+1}=\mathbf{z}_n+\frac{\Delta t}{6}(k_1+2k_2+2k_3+k_4)', '#FFFFFF'),
'recover':(r'\mathbf{T}=m\mathbf{a}-\mathbf{F}_{\mathrm{тяж}}-\mathbf{F}_{\mathrm{сопр}}-\mathbf{F}_{\mathrm{под}}', '#10253C'),
'visviva':(r'v=\sqrt{\mu\left(\frac{2}{r}-\frac{1}{a}\right)}', '#2266A8'),
}
meta={}
for key,(expr,color) in eq.items():
    expr=expr.replace(r'\displaystyle ','')
    target=out/(key+'.png')
    math_to_image('$'+expr+'$',target,prop=FontProperties(size=28),dpi=240,format='png',color=color)
    # math_to_image uses figure export: ensure transparent background via own tight figure.
    fig=plt.figure(figsize=(0.01,0.01),dpi=240)
    fig.patch.set_alpha(0)
    txt=fig.text(0,0,'$'+expr+'$',fontsize=28,color=color)
    fig.canvas.draw()
    bbox=txt.get_window_extent(fig.canvas.get_renderer())
    fig.set_size_inches((bbox.width+14)/240,(bbox.height+14)/240)
    txt.set_position((7/(bbox.width+14),(7-bbox.y0)/(bbox.height+14)))
    fig.savefig(target,dpi=240,transparent=True,pad_inches=0)
    plt.close(fig)
    with Image.open(target) as im: meta[key]={'file':str(target),'width':im.width,'height':im.height,'latex':expr}
(out/'meta.json').write_text(json.dumps(meta,ensure_ascii=False),encoding='utf-8')

