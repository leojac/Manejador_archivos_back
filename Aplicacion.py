import customtkinter as ctk
from Formulas import *

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")

class Login:
    def __init__(self):
        self.Root=ctk.CTk()
        self.Root.geometry("700X400")
        self.Root.title("Editor de archivos")
        self.Root.minsize(430, 500)
        

        self.Root.columnconfigure(0, weight=1)
        self.Root.columnconfigure(1, weight=3)
        
        frame=ctk.CTkFrame(master=self.Root)
        frame.pack(pady=10, padx=2, fill="both", expand=True)

        dicc = {"Comprimir imagenes": self.opcion_1,  "Comprimir carpetas imagenes": self.opcion_2, 
                "Unir imagenes a  un pdf": self.opcion_3, "convertir word a pdf":self.opcion_4,
                "pdf carpetas imagenes":self.opcion_5,"imagenes a diferentes tipos":self.opcion_6, 
                }

        claves = list(dicc.keys())
        valores = list(dicc.values())

        valor=-1
        for i in range(0,3): #eje y
            for j in range(0,2): #eje x
                valor+=1
                self.nombre = ctk.CTkButton(frame, text=claves[valor], command=valores[valor],
                                            width=200,height=62,corner_radius=10)
                self.nombre.grid(row=i, column=j+3, padx=(3,3), pady=(3,3)) 
        self.Root.mainloop()
  
    def Ejecuccion(self):
        Ubicacion = self.valor_ubicacion# Obtenemos el nombre de usuario
        destino = self.valor_destino # Obtenemos la contraseña
        Nuevo_nombre=self.nombre.get()
        deicision=self.valores
        if deicision==1:
            reduccion_imagen(Ubicacion,destino,Nuevo_nombre)
        elif deicision==2:
            reduccion_fotos_carpeta(Ubicacion,destino,Nuevo_nombre)
        elif deicision==3:
            unir_imagenes_a_pdf(Ubicacion,destino,Nuevo_nombre)           
        elif deicision==4:
            convertir_word_pdf(Ubicacion,destino,Nuevo_nombre)
        elif deicision==5:
            reduccion_carpeta_trasformacion_de_pdf(Ubicacion,destino,Nuevo_nombre)
        elif deicision==6:
            Terminacion=self.optionmenu_1.get()
            conversion_imagenes(Ubicacion,destino,Nuevo_nombre,Terminacion)
        else:
            print("no")
    
    def opcion_1(self):#Comprimir imagenes"
        valor=1
        titulo="Comprimir imagenes"
        self.inicializacion(titulo)
        self.Ubicacion_Seleccion_archivo()
        self.Destino_carpeta()
        self.Renombrar_basico()
        self.Boton_enter(valor)
        self.Root.mainloop()
        
    def opcion_2(self):#reduccion de peso carpetas completa con imagenes
        Valor=2 
        titulo="reduccion de peso carpetas completa con imagenes"
        self.inicializacion(titulo)
        self.Ubicacion_Seleccion_Documento()
        self.Destino_carpeta()
        self.Renombrar_basico()
        self.Boton_enter(Valor)
        self.Root.mainloop()

    def opcion_3(self):#Unir imagenes a  un pdf
        Valor=3 
        titulo="Unir imagenes a  un pdf"
        self.inicializacion(titulo)
        self.Ubicacion_Seleccion_Documento()
        self.Destino_carpeta()
        self.Renombrar_basico()
        self.Boton_enter(Valor)
        self.Root.mainloop()

    def opcion_4(self):#convertir word a pdf
        Valor=4
        titulo="convertir word a pdf"
        self.inicializacion(titulo)
        self.Ubicacion_Seleccion_archivo()
        self.Destino_carpeta()
        self.Renombrar_basico()
        self.Boton_enter(Valor)
        self.Root.mainloop()

    def opcion_5(self):#reduccion de carpetas de fotos y conversion de las mismas a pdf 
        Valor=5
        titulo="reduccion de carpetas de fotos y conversion de las mismas a pdf"
        self.inicializacion(titulo)
        self.Ubicacion_Seleccion_Documento()
        self.Destino_carpeta()
        self.Renombrar_basico()
        self.Boton_enter(Valor)
        self.Root.mainloop()

    def opcion_6(self):#imagenes convertor
        Valor=6
        titulo="imagenes convertor"
        self.inicializacion(titulo)
        self.Ubicacion_Seleccion_archivo()
        self.Destino_carpeta()
        self.Renombrar_con_terminacion()
        self.Boton_enter(Valor)
        self.Root.mainloop()

    def opcion_7(self):#Redimecion de imagenes
        print("6")

    def opcion_10(self):#Imprimir_pdfs
        print("6")

    def opcion_11(self):#abrir calculadora
        print("6")

    def opcion_12(self):#pendiente
        print("6")



    def inicializacion(self,titulo):
        self.Root=ctk.CTk()
        self.Root.geometry("400X500")
        self.Root.title("Opciones")
        self.Root.minsize(300, 200)
        # configure the grid
        self.Root.columnconfigure(0, weight=1)
        self.Root.columnconfigure(1, weight=3)
        self.Texto_titulo = ctk.CTkLabel(self.Root, text=titulo,)
        self.Texto_titulo.grid(columnspan=2, row=0, padx=5, pady=5)

    def Ubicacion_Seleccion_archivo(self):    
        # Ubicacion
        self.Texto_ubicacion = ctk.CTkLabel(self.Root, text="El archivo:")
        self.Texto_ubicacion.grid(column=1, row=1, padx=5, pady=5)
        self.valor_ubicacion=""
        
        self.ubicacion = ctk.CTkButton(self.Root, text="Buscar", command=self.Ubi_arch)
        self.ubicacion.grid(column=0, row=1, padx=5, pady=5)

    def Ubicacion_Seleccion_Documento(self):  
        # Ubicacion
        self.Texto_ubicacion = ctk.CTkLabel(self.Root, text="El documento:")
        self.Texto_ubicacion.grid(column=1, row=1, padx=5, pady=5)
        self.valor_ubicacion=""

        self.ubicacion = ctk.CTkButton(self.Root, text="Buscar", command=self.Ubi_carpeta)
        self.ubicacion.grid(column=0, row=1, padx=5, pady=5)

    def Destino_carpeta(self):
        self.Texto_destino = ctk.CTkLabel(self.Root, text="Se guardara el archivo en:")
        self.Texto_destino.grid(column=1, row=2, padx=5, pady=5)
        self.valor_destino=""

        self.destino = ctk.CTkButton(self.Root, text="Buscar", command=self.dest)
        self.destino.grid(column=0, row=2 ,padx=5, pady=5)  

    def Renombrar_basico(self):
        self.Texto_nombre = ctk.CTkLabel(self.Root, text="El nombre sera:")
        self.Texto_nombre.grid(column=0, row=3, padx=5, pady=5) 

        self.nombre = ctk.CTkEntry(self.Root, placeholder_text='Nuevo nombre')
        self.nombre.grid(column=1, row=3 ,padx=5, pady=5)        

    def Renombrar_con_terminacion(self):
        self.nombre = ctk.CTkEntry(self.Root, placeholder_text='Nuevo nombre')
        self.nombre.grid(column=0, row=3 ,padx=5, pady=5)

        self.optionmenu_1 = ctk.CTkOptionMenu(self.Root, values=[".ico", ".png", ".jpg"])
        self.optionmenu_1.grid(column=1, row=3, padx=5, pady=5)

    def Boton_enter(self,valor):
        self.valores=valor   
        self.button=ctk.CTkButton(self.Root, text="Entrar", command=self.Ejecuccion)
        self.button.grid(columnspan=2, row=4, padx=5, pady=15)

    def Ubi_arch(self):
        Archivo_carpeta=buscar_archivo()
        self.Texto_ubicacion.configure(text=Archivo_carpeta)
        self.valor_ubicacion=Archivo_carpeta

    def Ubi_carpeta(self):
        Archivo=buscar_carpeta()
        self.Texto_ubicacion.configure(text=Archivo)
        self.valor_ubicacion=Archivo

    def dest(self):
        Guardar=buscar_carpeta()
        self.Texto_destino.configure(text=Guardar)
        self.valor_destino=Guardar
