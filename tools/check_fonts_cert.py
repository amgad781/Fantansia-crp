import PyPDF2
reader = PyPDF2.PdfReader(open('test_certificate.pdf','rb'))
print('Pages:', len(reader.pages))

for i, page in enumerate(reader.pages):
    resources = page.get('/Resources', {})
    if hasattr(resources, 'get_object'):
        resources = resources.get_object()
    fonts = resources.get('/Font', {})
    if hasattr(fonts, 'get_object'):
        fonts = fonts.get_object()
    print('  Page', i+1, 'fonts type:', type(fonts))
    if hasattr(fonts, 'keys'):
        print('  Fonts:', list(fonts.keys()))
        for font_name, font_dict in fonts.items():
            if hasattr(font_dict, 'get_object'):
                font_dict = font_dict.get_object()
            if hasattr(font_dict, 'get'):
                base_font = font_dict.get('/BaseFont', 'Unknown')
                subtype = font_dict.get('/Subtype', 'Unknown')
                print('   ', font_name, 'BaseFont=', base_font, 'Subtype=', subtype)
                descriptor = font_dict.get('/FontDescriptor')
                if hasattr(descriptor, 'get_object'):
                    descriptor = descriptor.get_object()
                if descriptor:
                    print('    -> FontDescriptor PRESENT (embedded)')
                else:
                    print('    -> NO FontDescriptor (NOT embedded!)')
    else:
        print('  Fonts object is not a dict:', fonts)