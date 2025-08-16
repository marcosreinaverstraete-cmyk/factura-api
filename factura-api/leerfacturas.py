# -*- coding: utf-8 -*-
"""
Created on Fri Aug 15 18:42:51 2025

@author: cacor
"""

# -*- coding: utf-8 -*-
"""
Script local para subir facturas a Google Drive.
Se convertirá en un .exe.
"""

import os
from tkinter import Tk, filedialog, messagebox
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

# --- CONFIGURACIÓN LOCAL ---
# Ruta al archivo JSON de credenciales
SERVICE_ACCOUNT_FILE = 'C:/Users/cacor/Downloads/facturas-ocr-468901-35c6455b6d6b.json'
# ID de la carpeta de Google Drive donde quieres subir las facturas
# Puedes encontrar el ID en la URL de la carpeta: https://drive.google.com/drive/folders/ID_DE_LA_CARPETA
FOLDER_ID = "1MSE2LS6_suhIvWQNTjTzs7p7QnnkYGkr"

def upload_to_drive(file_path):
    """Sube un archivo a una carpeta de Google Drive."""
    try:
        # Autenticación con el archivo de credenciales
        creds = service_account.Credentials.from_service_account_file(
            SERVICE_ACCOUNT_FILE,
            scopes=['https://www.googleapis.com/auth/drive']
        )
        service = build('drive', 'v3', credentials=creds)

        file_metadata = {
            'name': os.path.basename(file_path),
            'parents': [FOLDER_ID]
        }
        media = MediaFileUpload(file_path, resumable=True)
        
        # Subir el archivo
        file = service.files().create(body=file_metadata, media_body=media, fields='id').execute()
        
        print(f"Archivo '{file_metadata['name']}' subido exitosamente con ID: {file.get('id')}")
        return True
    except Exception as e:
        messagebox.showerror("Error", f"Error subiendo el archivo: {e}")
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
        if upload_to_drive(file_path):
            messagebox.showinfo("Éxito", "¡Factura subida para su procesamiento! Los datos aparecerán pronto en la hoja de cálculo.")
        else:
            messagebox.showerror("Error", "No se pudo subir el archivo. Revisa el registro de errores.")