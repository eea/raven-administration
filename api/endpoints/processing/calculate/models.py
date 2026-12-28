from pydantic import BaseModel
from typing import Literal, Optional

Operator = Literal["+", "-", "*", "/"]


class InsertModel(BaseModel):
    primary: str
    secondary: str
    result: str
    operator: Operator
    create_group: Optional[bool] = False

    def __getitem__(self, key):
        return super().__getattribute__(key)


class UpdateModel(BaseModel):
    id: int
    primary: str
    secondary: str
    result: str
    operator: Operator

    def __getitem__(self, key):
        return super().__getattribute__(key)
