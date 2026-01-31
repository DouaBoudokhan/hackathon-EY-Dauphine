@echo off
set TESSDATA_PREFIX=%~dp0tessdata
call .venv\Scripts\activate.bat
python extract_pdf_text_ar.py --in pdf_files --out extracted_text --ocr-engine tesseract --dpi 150
pause
