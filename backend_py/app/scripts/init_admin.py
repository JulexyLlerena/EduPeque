import asyncio
import getpass
import sys

from app.core.config import get_settings
from app.core.database import close_pool, open_pool
from app.core.security import hash_password
from app.core.utils import is_valid_email
from app.repositories import admin_docente_repository


async def run_init_admin() -> None:
    settings = get_settings()
    settings.validate_startup()
    await open_pool(settings)

    try:
        if await admin_docente_repository.has_any_admin():
            print(
                "Ya existe un docente administrador activo en la base de datos. "
                "No se realizaron cambios."
            )
            return

        print("=== EduPeque | Registro Seguro del Docente Administrador Inicial ===")
        nombres = input("Nombres: ").strip()
        apellidos = input("Apellidos: ").strip()
        correo = input("Correo electrónico: ").strip().lower()
        especialidad = input("Especialidad (opcional): ").strip() or "Coordinación Académica"
        password = getpass.getpass("Contraseña (mínimo 8 caracteres): ")
        confirm = getpass.getpass("Confirmar contraseña: ")

        if len(nombres) < 2 or len(apellidos) < 2:
            raise ValueError("Nombres y apellidos válidos son obligatorios.")
        if not is_valid_email(correo):
            raise ValueError("El correo electrónico no tiene un formato válido.")
        if len(password) < 8 or len(password) > 72:
            raise ValueError("La contraseña debe tener entre 8 y 72 caracteres.")
        if password != confirm:
            raise ValueError("Las contraseñas no coinciden.")

        pw_hash = hash_password(password, rounds=12)
        docente_id = await admin_docente_repository.create_docente(
            correo=correo,
            password_hash=pw_hash,
            nombres=nombres,
            apellidos=apellidos,
            especialidad=especialidad,
            telefono_contacto=None,
            es_administrador=True,
        )
        print(f"Docente administrador inicial creado correctamente (ID docente: {docente_id}).")
    finally:
        await close_pool()


def main() -> None:
    if sys.platform == "win32":
        asyncio.run(run_init_admin(), loop_factory=asyncio.SelectorEventLoop)
    else:
        asyncio.run(run_init_admin())


if __name__ == "__main__":
    main()
