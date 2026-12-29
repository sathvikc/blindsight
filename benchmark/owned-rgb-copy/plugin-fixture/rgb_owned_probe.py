"""Local synthetic plugin for an actual entry point, not a package dependency."""
import hashlib
NAME='rgb_owned_probe';TITLE='RGB ownership probe'
def run(ctx):
 def sha(arr):return hashlib.sha256(arr.tobytes()).hexdigest()
 v=ctx.visual_pil;p=ctx.pil;before_rgb=sha(ctx.rgb);before_gray=sha(ctx.gray);initial=v.getpixel((0,0));v.putpixel((0,0),tuple(255-x for x in initial));after_v=v.getpixel((0,0));same_pixel=p.getpixel((0,0))==after_v
 unchanged_rgb=before_rgb==sha(ctx.rgb);unchanged_gray=before_gray==sha(ctx.gray);gray0=int(ctx.gray[0,0]);ctx.gray[0,0]=255-gray0;independent_gray=before_rgb==sha(ctx.rgb) and v.getpixel((0,0))==after_v;ctx.gray[0,0]=gray0;v.putpixel((0,0),initial)
 return dict(visual_same_pil=v is p,mutation_visible_in_pil=same_pixel,rgb_unchanged=unchanged_rgb,gray_unchanged=unchanged_gray,gray_mutation_independent=independent_gray,rgb_readonly=not ctx.rgb.flags.writeable,rgb_base=type(ctx.rgb.base).__name__,gray_writeable=bool(ctx.gray.flags.writeable),fp_closed_or_detached=getattr(p,'fp',None) is None)
def render(data):return ['actual local plugin ownership check']
