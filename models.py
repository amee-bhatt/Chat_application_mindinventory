from pydantic import BaseModel,Field
import re

class Registration(BaseModel):
    user_id : int
    username : str
    phone_number: str = Field(
    ...,
    min_length=10,
    max_length=20,
    regex="^\\+[1-9][0-9]{7,14}$" 
)

class Login(BaseModel):
    phone_number: str = Field(
    ...,
    min_length=10,
    max_length=20,
    regex="^\\+[1-9][0-9]{7,14}$" 
)