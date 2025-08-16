# -*- coding: utf-8 -*-
"""
Created on Wed Aug 13 16:15:49 2025

@author: cacor
"""

# -*- coding: utf-8 -*-
"""
Procesamiento de facturas desde imágenes o PDFs
Crea CSV separado o único según elección del usuario
"""

import base64
import requests
import json
import os
import csv
import time
from tkinter import Tk, filedialog
import fitz  # PyMuPDF

# --- CONFIGURACIÓN ---
GEMINI_API_KEY = "AIzaSyAcWgVYXKBSzIkFe7393rIM3-fQHWYnNUQ"
GEMINI_API_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-05-20:generateContent"

# --- FUNCIONES AUXILIARES ---
def encode_image_to_base64(image_path):
    mime_type_map = {'.jpg':'image/jpeg', '.jpeg':'image/jpeg', '.png':'image/png', '.webp':'image/webp'}
    _, ext = os.path.splitext(image_path)
    mime_type = mime_type_map.get(ext.lower())
    if not mime_type:
        raise ValueError(f"Tipo de archivo no soportado: {ext}")
    with open(image_path,"rb") as f:
        return base64.b64encode(f.read()).decode('utf-8'), mime_type

def call_gemini_api(base64_image_data, mime_type):
    prompt = """Extrae los datos de factura en JSON (invoiceNumber, invoiceDate, supplierName, supplierTaxId, customerName, customerTaxId, subtotal, taxAmount, totalAmount, currency, items)..."""
    headers={'Content-Type':'application/json'}
    payload = {
        "contents":[{"role":"user","parts":[{"text":prompt},{"inlineData":{"mimeType":mime_type,"data":base64_image_data}}]}],
        "generationConfig":{"responseMimeType":"application/json"}
    }
    for retry in range(5):
        try:
            r = requests.post(f"{GEMINI_API_URL}?key={GEMINI_API_KEY}", headers=headers, data=json.dumps(payload))
            r.raise_for_status()
            result = r.json()
            json_text = result['candidates'][0]['content']['parts'][0]['text']
            return json.loads(json_text)
        except Exception as e:
            time.sleep(2**retry)
    return None

def save_to_csv(data_list, output_filename):
    headers = ["Número de Factura","Fecha","Proveedor","CUIT Proveedor","Cliente","CUIT Cliente",
               "Subtotal","Impuesto","Total","Moneda","Descripción del Ítem","Cantidad","Precio Unitario","Total Ítem","Categoría"]
    try:
        with open(output_filename,'w',newline='',encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            for data in data_list:
                cat_default = "otros"
                if data.get('items'):
                    for item in data['items']:
                        writer.writerow([
                            data.get('invoiceNumber',''), data.get('invoiceDate',''), data.get('supplierName',''), data.get('supplierTaxId',''),
                            data.get('customerName',''), data.get('customerTaxId',''), data.get('subtotal',''), data.get('taxAmount',''),
                            data.get('totalAmount',''), data.get('currency',''), item.get('description',''), item.get('quantity',''),
                            item.get('unitPrice',''), item.get('lineTotal',''), cat_default
                        ])
                else:
                    writer.writerow([
                        data.get('invoiceNumber',''), data.get('invoiceDate',''), data.get('supplierName',''), data.get('supplierTaxId',''),
                        data.get('customerName',''), data.get('customerTaxId',''), data.get('subtotal',''), data.get('taxAmount',''),
                        data.get('totalAmount',''), data.get('currency',''), '', '', '', '', cat_default
                    ])
        print(f"Datos guardados en '{output_filename}'")
    except Exception as e:
        print(f"Error guardando CSV: {e}")

def convert_pdf_first_page_to_image(pdf_path, dpi=300):
    output_folder="temp_pdf_images"
    os.makedirs(output_folder, exist_ok=True)
    pdf_document=fitz.open(pdf_path)
    page=pdf_document[0]
    zoom=dpi/72
    mat=fitz.Matrix(zoom, zoom)
    pix=page.get_pixmap(matrix=mat)
    image_file=os.path.join(output_folder,f"{os.path.splitext(os.path.basename(pdf_path))[0]}_page_1.jpg")
    pix.save(image_file)
    return image_file

# --- SCRIPT PRINCIPAL ---
if __name__=="__main__":
    if not GEMINI_API_KEY:
        print("Agrega tu API key de Gemini")
        exit()

    root = Tk()
    root.withdraw()
    selected_files = filedialog.askopenfilenames(
        title="Selecciona imágenes o PDFs de facturas",
        filetypes=[("Archivos soportados","*.jpg *.jpeg *.png *.webp *.pdf")]
    )
    if not selected_files:
        print("No se seleccionaron archivos")
        exit()

    from tkinter import simpledialog, messagebox
    
    root = Tk()
    root.withdraw()
    choice = simpledialog.askstring(
        "Opción CSV",
        "¿Cómo quieres guardar los CSV?\n1 = Separado por factura\n2 = Todas juntas"
    )
    if not choice or choice.strip() not in ["1","2"]:
        messagebox.showinfo("Cancelado", "No se seleccionó una opción válida. Saliendo...")
        exit()
    
    # Convertimos a algo entendible para el resto del script
    choice = "S" if choice.strip() == "1" else "U"

    all_data = []

    for file_path in selected_files:
        try:
            if file_path.lower().endswith(".pdf"):
                print(f"Convirtiendo PDF a imagen: {file_path}")
                image_path = convert_pdf_first_page_to_image(file_path)
            else:
                image_path = file_path

            print(f"Procesando {image_path}...")
            b64_data, mime_type = encode_image_to_base64(image_path)
            data = call_gemini_api(b64_data, mime_type)
            if data:
                print(json.dumps(data, indent=2, ensure_ascii=False))
                if choice=="S":
                    csv_file = f"factura_{data.get('invoiceNumber','sin_numero')}.csv"
                    save_to_csv([data], csv_file)
                else:
                    all_data.append(data)
            else:
                print("No se extrajeron datos de la factura")
        except Exception as e:
            print(f"Error procesando {file_path}: {e}")

    if choice=="U" and all_data:
        save_to_csv(all_data, "facturas_todas.csv")
