"""Lo que solo existe en AWS: entrar a la base con un permiso que dura poco, y leer las claves guardadas."""

from __future__ import annotations

import os

import boto3


def database_token(host: str, port: int, user: str) -> str:
    """Un permiso de 15 minutos para entrar a la base. Se firma aquí mismo: no hace un pedido."""
    client = boto3.client("rds", region_name=os.environ["AWS_REGION"])
    return str(client.generate_db_auth_token(DBHostname=host, Port=port, DBUsername=user))


def read_parameter(name: str) -> str:
    """Una clave de Parameter Store."""
    client = boto3.client("ssm", region_name=os.environ["AWS_REGION"])
    found = client.get_parameters(Names=[name], WithDecryption=True)["Parameters"]
    return str(found[0]["Value"]).strip() if found else ""
