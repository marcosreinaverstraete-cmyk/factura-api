# -*- coding: utf-8 -*-
"""
Created on Tue Aug 12 23:57:20 2025

@author: cacor
"""
import base64
import requests
import json
import os
import csv
import time
import threading
from tkinter import Tk, filedialog, Text, Button, END, Label, Scrollbar, RIGHT, Y

# --- CONFIGURACIÓN ---
GEMINI_API_KEY = "AIzaSyAcWgVYXKBSzIkFe7393rIM3-fQHWYnNUQ"
GEMINI_API_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-05-20:generateContent"

# --- Funciones auxiliares (iguales que tenías) ---

def encode_image_to_base64(image_path):
    if not os.path.exists(image_path):
        raise FileNotFoundError(f"El archivo no existe: {image_path}")

    mime_type_map = {
        '.jpg': 'image/jpeg',
        '.jpeg': 'image/jpeg',
        '.png': 'image/png',
        '.webp': 'image/webp'
    }
    _, ext = os.path.splitext(image_path)
    mime_type = mime_type_map.get(ext.lower())
    if not mime_type:
        raise ValueError(f"Tipo no soportado: {ext}")

    with open(image_path, "rb") as f:
        encoded = base64.b64encode(f.read()).decode('utf-8')
    return encoded, mime_type

def call_gemini_api(base64_image_data, mime_type):
    prompt = """
    Extrae los siguientes detalles de esta imagen de factura y proporcióname un objeto JSON. Si un campo no se encuentra, usa "null".
    ...
    (Aquí pones tu prompt completo de antes)
    """
    headers = {'Content-Type': 'application/json'}
    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {"text": prompt},
                    {"inlineData": {"mimeType": mime_type, "data": base64_image_data}}
                ]
            }
        ],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseSchema": {
                # Igual que antes, schema JSON
            }
        }
    }

    retry_count = 0
    max_retries = 5
    initial_delay = 1

    while retry_count < max_retries:
        try:
            response = requests.post(f"{GEMINI_API_URL}?key={GEMINI_API_KEY}", headers=headers, data=json.dumps(payload))
            response.raise_for_status()
            result = response.json()
            if result.get('candidates') and result['candidates'][0].get('content') and result['candidates'][0]['content'].get('parts'):
                json_text = result['candidates'][0]['content']['parts'][0].get('text')
                return json.loads(json_text)
            else:
                return None
        except requests.exceptions.HTTPError as http_err:
            if http_err.response.status_code == 429:
                delay = initial_delay * (2 ** retry_count)
                time.sleep(delay)
                retry_count += 1
            else:
                return None
        except Exception:
            return None
    return None

def save_to_csv(data, output_filename):
    headers = [
        "Número de Factura", "Fecha Factura", "Proveedor", "CUIT Proveedor",
        "Cliente", "CUIT Cliente", "Subtotal", "Impuesto",
        "Total", "Moneda", "Descripción Ítem", "Cantidad Ítem",
        "Precio Unitario Ítem", "Total Ítem", "Categoría"
    ]

    try:
        with open(output_filename, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(headers)
            if data and data.get('items'):
                for item in data['items']:
                    categoria = inferir_categoria(item.get('description', ''))
                    row = [
                        data.get('invoiceNumber', ''),
                        data.get('invoiceDate', ''),
                        data.get('supplierName', ''),
                        data.get('supplierTaxId', ''),
                        data.get('customerName', ''),
                        data.get('customerTaxId', ''),
                        data.get('subtotal', ''),
                        data.get('taxAmount', ''),
                        data.get('totalAmount', ''),
                        data.get('currency', ''),
                        item.get('description', ''),
                        item.get('quantity', ''),
                        item.get('unitPrice', ''),
                        item.get('lineTotal', ''),
                        categoria
                    ]
                    writer.writerow(row)
            elif data:
                categoria = "otros"
                row = [
                    data.get('invoiceNumber', ''),
                    data.get('invoiceDate', ''),
                    data.get('supplierName', ''),
                    data.get('supplierTaxId', ''),
                    data.get('customerName', ''),
                    data.get('customerTaxId', ''),
                    data.get('subtotal', ''),
                    data.get('taxAmount', ''),
                    data.get('totalAmount', ''),
                    data.get('currency', ''),
                    '', '', '', '',
                    categoria
                ]
                writer.writerow(row)
            else:
                return False
        return True
    except Exception:
        return False

# --- Categorías simples basadas en palabras clave ---
def inferir_categoria(descripcion):
    desc = descripcion.lower()
    if any(palabra in desc for palabra in ["papel", "lápiz", "bolígrafo", "escritura", "carpeta"]):
        return "oficina"
    if any(palabra in desc for palabra in ["manzana", "pan", "carne", "comida", "bebida"]):
        return "comida"
    if any(palabra in desc for palabra in ["guante", "insumo", "material", "producto"]):
        return "insumos"
    return "otros"

# --- Interfaz gráfica con Tkinter ---

class App:
    def __init__(self, master):
        self.master = master
        master.title("Procesador de Facturas con IA")

        self.label = Label(master, text="Selecciona una o más imágenes de factura para procesar")
        self.label.pack(pady=5)

        self.btn_select = Button(master, text="Seleccionar Archivos", command=self.select_files)
        self.btn_select.pack(pady=5)

        self.text = Text(master, height=20, width=80)
        self.text.pack(padx=10, pady=10)

        # Scrollbar
        self.scrollbar = Scrollbar(master)
        self.scrollbar.pack(side=RIGHT, fill=Y)
        self.text.config(yscrollcommand=self.scrollbar.set)
        self.scrollbar.config(command=self.text.yview)

    def log(self, message):
        self.text.insert(END, message + "\n")
        self.text.see(END)
        self.master.update()

    def select_files(self):
        file_paths = filedialog.askopenfilenames(
            title="Selecciona imágenes de factura",
            filetypes=[("Imágenes", "*.jpg *.jpeg *.png *.webp")]
        )
        if not file_paths:
            self.log("No se seleccionaron archivos.")
            return

        # Ejecutar el procesamiento en otro hilo para no bloquear la interfaz
        threading.Thread(target=self.process_files, args=(file_paths,)).start()

    def process_files(self, file_paths):
        if GEMINI_API_KEY == "TU_API_KEY_AQUI" or not GEMINI_API_KEY:
            self.log("ERROR: Debes configurar tu clave API en el código.")
            return

        for image_path in file_paths:
            self.log(f"Procesando: {image_path}")
            try:
                base64_data, mime_type = encode_image_to_base64(image_path)
                self.log("Imagen codificada.")
                self.log("Llamando a la API de Gemini...")
                data = call_gemini_api(base64_data, mime_type)
                if data:
                    self.log("Datos extraídos correctamente.")
                    csv_filename = f"factura_{data.get('invoiceNumber', 'sin_numero')}.csv"
                    guardado = save_to_csv(data, csv_filename)
                    if guardado:
                        self.log(f"Archivo CSV guardado: {csv_filename}")
                    else:
                        self.log("Error guardando CSV.")
                else:
                    self.log("No se pudieron extraer datos.")
            except Exception as e:
                self.log(f"Error procesando {image_path}: {e}")

        self.log("¡Procesamiento finalizado!")

if __name__ == "__main__":
    root = Tk()
    app = App(root)
    root.mainloop()
