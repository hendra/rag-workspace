import asyncio

from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.core.security import decrypt_secret, encrypt_secret
from app.models.core import ProviderConfig


async def main() -> None:
    settings = get_settings()
    primary = settings.credentials_encryption_key or settings.secret_key
    keys = [primary]
    if settings.credentials_encryption_key_previous:
        keys.append(settings.credentials_encryption_key_previous)

    async with SessionLocal() as db:
        res = await db.execute(
            select(ProviderConfig).where(ProviderConfig.encrypted_secret.is_not(None))
        )
        rows = res.scalars().all()
        migrated = 0
        for row in rows:
            raw = decrypt_secret(row.encrypted_secret, keys)
            if raw is None:
                print(f"skip id={row.id} name={row.name}: could not decrypt")
                continue
            new_val = encrypt_secret(raw, primary)
            if new_val != row.encrypted_secret:
                row.encrypted_secret = new_val
                migrated += 1
        await db.commit()
        print(f"migrated={migrated} total={len(rows)}")


if __name__ == "__main__":
    asyncio.run(main())
