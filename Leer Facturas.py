
import base64
import requests
import json
import os
import csv
import time
from tkinter import Tk, filedialog

# --- CONFIGURACIÓN ---
# ¡IMPORTANTE! Pega aquí tu clave de API de Gemini.
# Puedes obtener una en https://aistudio.google.com/app/apikey
GEMINI_API_KEY = "AIzaSyAcWgVYXKBSzIkFe7393rIM3-fQHWYnNUQ"
GEMINI_API_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-05-20:generateContent"

# --- FUNCIONES AUXILIARES ---

def encode_image_to_base64(image_path):
    """
    Codifica una imagen en formato Base64.
    Soporta JPG, PNG, WEBP.
    """
    if not os.path.exists(image_path):
        raise FileNotFoundError(f"El archivo de imagen no existe: {image_path}")

    # Determinar el tipo MIME basado en la extensión del archivo
    mime_type_map = {
        '.jpg': 'image/jpeg',
        '.jpeg': 'image/jpeg',
        '.png': 'image/png',
        '.webp': 'image/webp'
    }
    _, ext = os.path.splitext(image_path)
    mime_type = mime_type_map.get(ext.lower())

    if not mime_type:
        raise ValueError(f"Tipo de archivo no soportado: {ext}. Soporta JPG, PNG, WEBP.")

    with open(image_path, "rb") as image_file:
        encoded_string = base64.b64encode(image_file.read()).decode('utf-8')
    return encoded_string, mime_type

def call_gemini_api(base64_image_data, mime_type):
    """
    Llama a la API de Gemini para extraer datos de la imagen.
    Implementa reintentos con backoff exponencial para manejar límites de tasa.
    """
    prompt = """
    Extrae los siguientes detalles de esta imagen de factura y proporcióname un objeto JSON. Si un campo no se encuentra, usa "null".

    Campos requeridos:
    - invoiceNumber (Número de factura)
    - invoiceDate (Fecha de factura en formato YYYY-MM-DD)
    - supplierName (Nombre del proveedor)
    - supplierTaxId (CUIT o NIF del proveedor)
    - customerName (Nombre del cliente/receptor)
    - customerTaxId (CUIT o NIF del cliente/receptor)
    - subtotal (Monto del subtotal, puede incluir símbolo de moneda)
    - taxAmount (Monto del impuesto, puede incluir símbolo de moneda)
    - totalAmount (Monto total, puede incluir símbolo de moneda)
    - currency (Moneda, por ejemplo, "ARS", "USD")
    - items (Un array de objetos, donde cada objeto representa una línea de artículo con:
        - description (Descripción del artículo)
        - quantity (Cantidad)
        - unitPrice (Precio unitario, puede incluir símbolo de moneda)
        - lineTotal (Total de la línea de artículo, puede incluir símbolo de moneda)
    )

    Ejemplo de formato de respuesta JSON:
    {
        "invoiceNumber": "F001-00012345",
        "invoiceDate": "2023-10-26",
        "supplierName": "Nombre del Proveedor S.A.",
        "supplierTaxId": "30-12345678-9",
        "customerName": "Nombre del Cliente SRL",
        "customerTaxId": "20-98765432-1",
        "subtotal": "100.00",
        "taxAmount": "21.00",
        "totalAmount": "121.00",
        "currency": "ARS",
        "items": [
            {
                "description": "Producto A",
                "quantity": "2",
                "unitPrice": "50.00",
                "lineTotal": "100.00"
            }
        ]
    }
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
                "type": "OBJECT",
                "properties": {
                    "invoiceNumber": {"type": "STRING", "nullable": True},
                    "invoiceDate": {"type": "STRING", "nullable": True},
                    "supplierName": {"type": "STRING", "nullable": True},
                    "supplierTaxId": {"type": "STRING", "nullable": True},
                    "customerName": {"type": "STRING", "nullable": True},
                    "customerTaxId": {"type": "STRING", "nullable": True},
                    "subtotal": {"type": "STRING", "nullable": True},
                    "taxAmount": {"type": "STRING", "nullable": True},
                    "totalAmount": {"type": "STRING", "nullable": True},
                    "currency": {"type": "STRING", "nullable": True},
                    "items": {
                        "type": "ARRAY",
                        "items": {
                            "type": "OBJECT",
                            "properties": {
                                "description": {"type": "STRING", "nullable": True},
                                "quantity": {"type": "STRING", "nullable": True},
                                "unitPrice": {"type": "STRING", "nullable": True},
                                "lineTotal": {"type": "STRING", "nullable": True}
                            }
                        },
                        "nullable": True
                    }
                }
            }
        }
    }

    retry_count = 0
    max_retries = 5
    initial_delay = 1  # segundos

    while retry_count < max_retries:
        try:
            response = requests.post(f"{GEMINI_API_URL}?key={GEMINI_API_KEY}",
                                     headers=headers,
                                     data=json.dumps(payload))
            response.raise_for_status()  # Lanza una excepción para errores HTTP (4xx o 5xx)

            result = response.json()
            if result.get('candidates') and result['candidates'][0].get('content') and \
               result['candidates'][0]['content'].get('parts') and \
               result['candidates'][0]['content']['parts'][0].get('text'):
                json_text = result['candidates'][0]['content']['parts'][0]['text']
                return json.loads(json_text)
            else:
                print("Error: Estructura de respuesta inesperada de la API de Gemini.")
                print(f"Respuesta completa: {result}")
                return None
        except requests.exceptions.HTTPError as http_err:
            if http_err.response.status_code == 429:  # Too Many Requests
                delay = initial_delay * (2 ** retry_count)
                print(f"Demasiadas solicitudes (429). Reintentando en {delay} segundos...")
                time.sleep(delay)
                retry_count += 1
            else:
                print(f"Error HTTP al llamar a la API de Gemini: {http_err}")
                return None
        except requests.exceptions.RequestException as req_err:
            print(f"Error de red o conexión al llamar a la API de Gemini: {req_err}")
            return None
        except json.JSONDecodeError as json_err:
            print(f"Error al decodificar la respuesta JSON de la API: {json_err}")
            print(f"Texto de respuesta recibido: {response.text if 'response' in locals() else 'N/A'}")
            return None
        except Exception as e:
            print(f"Ocurrió un error inesperado: {e}")
            return None

    print("Se excedió el número máximo de reintentos. No se pudo procesar la factura.")
    return None

def save_to_csv(data, output_filename):
    """
    Guarda los datos extraídos en un archivo CSV.
    Crea una fila por cada ítem de la factura.
    """
    headers = [
        "Número de Factura", "Fecha", "Proveedor", "CUIT Proveedor",
        "Cliente", "CUIT Cliente", "Subtotal", "Impuesto",
        "Total", "Moneda", "Descripción del Ítem", "Cantidad",
        "Precio Unitario", "Total Ítem", "Categoría"
    ]

    try:
        with open(output_filename, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(headers) # Escribir encabezados

            categoria_default = "otros"

            # Si hay ítems, escribir una fila por cada ítem
            if data and data.get('items'):
                for item in data['items']:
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
                        categoria_default
                    ]
                    writer.writerow(row)
            # Si no hay ítems o la sección de ítems está vacía, escribir una sola fila con los datos principales
            elif data:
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
                    '', '', '', '', # Campos de ítems vacíos
                    categoria_default
                ]
                writer.writerow(row)
            else:
                print("No hay datos para guardar en CSV.")

        print(f"Datos guardados exitosamente en '{output_filename}'")
        return True
    except IOError as e:
        print(f"Error al escribir en el archivo CSV: {e}")
        return False
    except Exception as e:
        print(f"Ocurrió un error inesperado al guardar CSV: {e}")
        return False
if __name__ == "__main__":
    if GEMINI_API_KEY == "YOUR_GEMINI_API_KEY_HERE" or not GEMINI_API_KEY:
        print("¡ADVERTENCIA! Por favor, reemplaza 'YOUR_GEMINI_API_KEY_HERE' con tu clave de API de Gemini real.")
        print("Puedes obtener una clave en https://aistudio.google.com/app/apikey")
        exit()

    # Ventana para seleccionar varias imágenes
    root = Tk()
    root.withdraw()
    image_paths = filedialog.askopenfilenames(
        title="Selecciona una o más imágenes de factura",
        filetypes=[("Imágenes", "*.jpg *.jpeg *.png *.webp")]
    )

    if not image_paths:
        print("No se seleccionaron archivos.")
        exit()

    for image_path in image_paths:
        try:
            print(f"\nProcesando archivo: {image_path}")
            base64_data, mime_type = encode_image_to_base64(image_path)
            print("Imagen cargada y codificada.")

            print("Procesando factura con IA de Gemini...")
            extracted_invoice_data = call_gemini_api(base64_data, mime_type)

            if extracted_invoice_data:
                print("\n--- Datos extraídos (JSON) ---")
                print(json.dumps(extracted_invoice_data, indent=2, ensure_ascii=False))
                print("------------------------------")

                output_csv_filename = f"factura_{extracted_invoice_data.get('invoiceNumber', 'sin_numero')}.csv"
                save_to_csv(extracted_invoice_data, output_csv_filename)
            else:
                print("No se pudieron extraer datos de la factura.")

        except Exception as e:
            print(f"Ocurrió un error procesando {image_path}: {e}")
