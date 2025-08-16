# -*- coding: utf-8 -*-
"""
Created on Fri Aug 15 15:59:00 2025

@author: cacor
"""

# -*- coding: utf-8 -*-
"""
Script local para subir facturas a Google Cloud Storage.
Se convertirá en un .exe.
"""

import os
from tkinter import Tk, filedialog, messagebox
from google.cloud import storage

# --- CONFIGURACIÓN LOCAL ---
# Reemplaza esto con la ruta real a tu archivo JSON de credenciales
# Para producción, es mejor usar variables de entorno
os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = 'C:/Users/cacor/Downloads/facturas-ocr-468901-35c6455b6d6b.json'

BUCKET_NAME = "lector-facturas-rv" # Reemplaza con el nombre de tu bucket

def upload_to_gcs(file_path):
    """Sube un archivo a un bucket de Google Cloud Storage."""
    try:
        storage_client = storage.Client()
        bucket = storage_client.bucket(BUCKET_NAME)
        blob = bucket.blob(os.path.basename(file_path))

        blob.upload_from_filename(file_path)
        print(f"Archivo {os.path.basename(file_path)} subido a {BUCKET_NAME}.")
        return True
    except Exception as e:
        print(f"Error subiendo el archivo: {e}")
        return False
# --- SCRIPT PRINCIPAL ---
if __name__ == "__main__":
    root = Tk()
    root.withdraw()
    
    file_path = filedialog.askopenfilename(
        title="Selecciona una factura para procesar",
        filetypes=[("Archivos soportados", "*.jpg *.jpeg *.png *.webp *.pdf")]
    )
    
    if not file_path:
        messagebox.showinfo("Cancelado", "No se seleccionó ningún archivo. Saliendo...")
    else:
        print(f"Seleccionado: {file_path}")
        if upload_to_gcs(file_path):
            messagebox.showinfo("Éxito", "¡Factura subida para su procesamiento! Los datos aparecerán pronto en la hoja de cálculo.")
        else:
            messagebox.showerror("Error", "No se pudo subir el archivo. Revisa el registro de errores.")