# -*- coding: utf-8 -*-
"""
Created on Fri Aug 15 23:30:41 2025

@author: cacor
"""

from fastapi import FastAPI, File, UploadFile
from fastapi.responses import JSONResponse
import uvicorn
import os
import base64
import json
import fitz  # PyMuPDF

app = FastAPI()

@app.post("/procesar-factura/")
async def procesar_factura(file: UploadFile = File(...)):
    try:
        ext = os.path.splitext(file.filename)[1].lower()
        temp_path = f"temp_upload{ext}"
        with open(temp_path, "wb") as f:
            f.write(await file.read())

        if ext == ".pdf":
            image_path = convert_pdf_first_page_to_image(temp_path)
        else:
            image_path = temp_path

        b64_data, mime_type = encode_image_to_base64(image_path)
        data = call_gemini_api(b64_data, mime_type)

        os.remove(temp_path)
        if ext == ".pdf":
            os.remove(image_path)

        if data:
            return JSONResponse(content=data)
        else:
            return JSONResponse(content={"error": "No se extrajeron datos"}, status_code=400)

    except Exception as e:
        return JSONResponse(content={"error": str(e)}, status_code=500)

# Ejecutar localmente
if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)