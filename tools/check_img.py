from PIL import Image
img = Image.open('assets/certificate.jpg')
print('Original:', img.size, img.mode, img.format)
img2 = Image.open('assets/certificate_new.jpg')
print('New:', img2.size, img2.mode, img2.format)