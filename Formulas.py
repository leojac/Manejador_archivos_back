import os #carpta
from PIL import Image
import img2pdf
from docx2pdf import convert #pip install docx2pdf
from tkinter import filedialog

def reduccion_imagen(Archivo,destino,renombre): #reduccion_leo('Next dimension 010')
    input_img = Image.open(Archivo)
    input_img.save((f'{destino}/{renombre}.jpg'), optimize=True, quality=50)

def reduccion_fotos_carpeta(carpeta,nueva_carpeta,nombre_carpeta): 
    imgs = []
    ima_nom_nuevo = []
    porcentaje=70
    #crea carpeta
    nombre_nuevo=str(f'{nueva_carpeta}/{nombre_carpeta}')
    try:
        os.mkdir(nombre_nuevo)
    except OSError as e:
        print(f'ya existe {nombre_nuevo},asdasdsa {carpeta}')
    for r, _, f in os.walk(carpeta):
        for fname in f:
            ps=str(carpeta)+'/'+str(fname)
            ima_nom_nuevo=str(f'imag_opt_{fname}')
            input_img = Image.open(ps)
            input_img.save((f'{nombre_nuevo}/{ima_nom_nuevo}'), optimize=True, quality=50)

def unir_imagenes_a_pdf_A4(Carpeta,Nombre_pdf):
    a4inpt = (img2pdf.mm_to_pt(210),img2pdf.mm_to_pt(297))
    layout_fun = img2pdf.get_layout_fun(a4inpt)
    
    dirname = Carpeta
    nombre=(str(Nombre_pdf)+".pdf")
    imgs = []
    for r, _, f in os.walk(dirname):
        for fname in f:
    #		if not fname.endswith(".jpg"):
    #			continue
            imgs.append(os.path.join(r, fname))
    with open(nombre,"wb") as f:
        f.write(img2pdf.convert(imgs, layout_fun=layout_fun))
    print(dirname)

def unir_imagenes_a_pdf(Ubicacion,Destino,Nombre_pdf):
    nombre=(str(Nombre_pdf)+".pdf")
    imgs = []
    for r, _, f in os.walk(Ubicacion):
        for fname in f:
            imgs.append(os.path.join(r, fname))
    with open((f'{Destino}/{nombre}'),"wb") as f:
        f.write(img2pdf.convert(imgs))
    print(Ubicacion)

def convertir_word_pdf(Ubicacion,Destino,Renombre): 
    inputFile = (Ubicacion)
    outputFile = (f'{Destino}/{Renombre}.pdf')
    convert(inputFile, outputFile)

def reduccion_carpeta_trasformacion_de_pdf(carpeta,destino,Nombre_pdf):
    reduccion_fotos_carpeta(carpeta,destino,(f"imagenes opt {Nombre_pdf}"))
    nombre_nuevo=str(f'{carpeta}')
    unir_imagenes_a_pdf(nombre_nuevo,destino,Nombre_pdf)

def buscar_carpeta():
    Url_carpeta=filedialog.askdirectory(title="abrir")
    return Url_carpeta
    
def buscar_archivo():
    Url_imagen=filedialog.askopenfilename(title="abrir")
    return Url_imagen

def conversion_imagenes(archivo,destino,renombre,terminacion):
        input_img = Image.open(archivo)
        input_img.save((f'{destino}/{renombre}{terminacion}'), optimize=True, quality=50)


def conversion_imagenes_carpeta(carpeta,nueva_carpeta,nombre_carpeta): 
    imgs = []
    ima_nom_nuevo = []
    porcentaje=70
    i=0
    #crea carpeta
    nombre_nuevo=str(f'{nueva_carpeta}/{nombre_carpeta}')
    try:
        os.mkdir(nombre_nuevo)
    except OSError as e:
        print(f'ya existe {nombre_nuevo},asdasdsa {carpeta}')
    for r, _, f in os.walk(carpeta):
        i=i+1
        for fname in f:
            ps=str(carpeta)+'/'+str(fname)
            ima_nom_nuevo=str(f'imag_opt_{fname}.png')
            input_img = Image.open(ps)
            input_img.save((f'{nombre_nuevo}/{ima_nom_nuevo}'), optimize=True, quality=50)
            print(f'{f}  //////    {fname}  //////    {r}  //////    {i} ')
            