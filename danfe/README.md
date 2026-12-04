# KMKC Transportes & Turismo – Gestão Financeira (Django + Tailwind + HTMX + Tabulator)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py makemigrations notas && python manage.py migrate
python manage.py createsuperuser   # opcional
python manage.py popular_demo   # opcional: dados de exemplo do protótipo
python manage.py runserver
```
Abra http://127.0.0.1:8000

- Defina `MINHA_EMPRESA_CNPJ` em `config/settings.py` (notas emitidas por você = Entrada; demais = Saída).
- A leitura (`notas/services.py`) usa a chave de acesso de 44 dígitos (nº da nota, CNPJ emitente) + regex para valor/datas.
- PDFs escaneados: adicione OCR (ocrmypdf/pytesseract) em `ler_danfe`.
- Tailwind/HTMX/Tabulator/Chart.js vêm por CDN; para produção, compile o Tailwind.
- Células de Cliente, Número, Valor e Status são editáveis na tabela (estilo Excel) e salvam via fetch.
