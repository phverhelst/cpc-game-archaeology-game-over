"""Contact sheet of the frames written by sim/test_render.js (build/render_test.png; game material)."""
import base64, json
from PIL import Image
d = json.load(open('build/render_test.json'))
sheet = Image.new('RGB', (240 * 4, 112 * 2 * 4), (30, 30, 30))
for row, part in enumerate(('1', '2')):
    pal = [tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in d[part]['pal']]
    fr = d[part]['frames']
    for k in range(8):
        f = fr[min(len(fr) - 1, k * len(fr) // 8)]
        px = base64.b64decode(f)
        img = Image.new('RGB', (120, 112))
        img.putdata([pal[p] for p in px])
        img = img.resize((240, 224), Image.NEAREST)
        sheet.paste(img, ((k % 4) * 240, (row * 2 + k // 4) * 224))
sheet.save('build/render_test.png')
