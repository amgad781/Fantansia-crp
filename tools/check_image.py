from PIL import Image
img = Image.open(r'D:\zewiel\Freelance\Fantasia\Fantasiasystem\Fantasiaapp\fantasia_crp_v02\copy3\assets\certificate.jpg')
print(f'Width: {img.width}px')
print(f'Height: {img.height}px')
print(f'Mode: {img.mode}')
print(f'DPI: {img.info.get("dpi", "unknown")}')
print(f'Format: {img.format}')
img.close()