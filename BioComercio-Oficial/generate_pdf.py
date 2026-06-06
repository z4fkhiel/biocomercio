from fpdf import FPDF
from pathlib import Path
import textwrap

files = [
    Path('requirements.txt'),
    Path('run.py'),
    Path('app/__init__.py'),
    Path('app/routes.py'),
    Path('app/database.py'),
    Path('app/assistant_service.py'),
    Path('app/privacy_proxy.py'),
    Path('templates/index.html'),
    Path('docs/SISTEMA.md'),
    Path('docs/PERSONALIDAD.md'),
]

pdf = FPDF(unit='mm', format='A4')
pdf.set_auto_page_break(auto=True, margin=12)


def safe_text(text: str) -> str:
    return text.encode('latin-1', errors='replace').decode('latin-1')

for file_path in files:
    if not file_path.exists():
        continue
    pdf.add_page()
    pdf.set_font('Helvetica', 'B', 14)
    pdf.cell(0, 10, safe_text(f'Archivo: {file_path}'), new_x='LMARGIN', new_y='NEXT')
    pdf.set_font('Helvetica', '', 10)
    pdf.cell(0, 8, safe_text('Contenido del archivo con líneas numeradas'), new_x='LMARGIN', new_y='NEXT')
    pdf.ln(2)
    pdf.set_font('Courier', '', 8)
    with file_path.open('r', encoding='utf-8', errors='replace') as f:
        for i, raw_line in enumerate(f, 1):
            line = raw_line.rstrip('\n').replace('\t', '    ')
            numbered = safe_text(f'{i:04d}: {line}')
            if numbered.strip() == '':
                pdf.cell(0, 4.5, '', new_x='LMARGIN', new_y='NEXT')
                continue
            for wrapped in textwrap.wrap(numbered, width=115, replace_whitespace=False, break_long_words=True):
                pdf.cell(0, 4.5, wrapped, new_x='LMARGIN', new_y='NEXT')

out_file = Path('BioComercio_Codigo_Completo.pdf')
pdf.output(str(out_file))
print(out_file.name)
