@echo off
cd /d D:\zewiel\Freelance\Fantasia\Fantasiasystem\Fantasiaapp\fantasia_crp_v02\copy3
venv\Scripts\python.exe -c "
import PyPDF2
reader = PyPDF2.PdfReader(open('test_receipt.pdf','rb'))
print('Pages:', len(reader.pages))
fonts = reader.pages[0].get('/Resources',{}).get('/Font',{})
print('Fonts:', list(fonts.keys()) if fonts else 'None')
for font_name, font_dict in fonts.items():
    if hasattr(font_dict, 'get'):
        base_font = font_dict.get('/BaseFont', 'Unknown')
        subtype = font_dict.get('/Subtype', 'Unknown')
        print('  ', font_name, 'BaseFont=', base_font, 'Subtype=', subtype)
        descriptor = font_dict.get('/FontDescriptor')
        if descriptor:
            print('    -> FontDescriptor PRESENT (embedded)')
        else:
            print('    -> NO FontDescriptor (NOT embedded!)')
"
pause