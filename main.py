from fastapi import FastAPI, WebSocket

app = FastAPI()
from typing import List

from fastapi import FastAPI, WebSocket, WebSocketDisconnect,Depends,HTTPException,status
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime
import json
from models import Registration,Login
from sqlalchemy import create_engine,declarative_base,Column,Integer,String
from sqlalchemy.orm import sessionmaker
from jose import jwt
from fastapi.security import OAuth2PasswordBearer

database_url = "postgresql://postgres:postgres@localhost/user_info"
engine = create_engine(database_url)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")

Base = declarative_base()

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, unique=True, index=True)
    username = Column(String, index=True)
    phone_number = Column(String, unique=True, index=True)

def get_current_user(token: str = Depends(oauth2_scheme), db: SessionLocal = Depends(get_db)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, "your_secret_key", algorithms=["HS256"])
        mobile_number: int = payload.get("sub")
        if mobile_number is None:
            raise credentials_exception
    except:
        raise credentials_exception
    user = db.query(User).filter(User.phone_number == mobile_number).first()
    if user is None:
        raise credentials_exception
    return user

def crete_access_token(data: dict):
    to_encode = data.copy()
    encoded_jwt = jwt.encode(to_encode, "your_secret_key", algorithm="HS256")
    return encoded_jwt

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def register_user(registration: Registration, db: SessionLocal = Depends(get_db)):
    db_user = db.query(User).filter(User.phone_number == registration.phone_number).first()
    if db_user:
        raise HTTPException(status_code=400, detail="Phone number already registered")
    new_user = User(
        user_id=registration.user_id,
        username=registration.username,
        phone_number=registration.phone_number
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return {"message": "User registered successfully", "user_id": new_user.user_id}

Base.metadata.create_all(bind=engine)

connected_users = {}
messagehistory = {}

@app.post("/register")
def register_user(registration: Registration, db: SessionLocal = Depends(get_db)):
    return register_user(registration, db)

@app.post("/login")
def login_user(login: Login, db: SessionLocal = Depends(get_db)):
    db_user = db.query(User).filter(User.phone_number == login.phone_number).first()
    if not db_user:
        raise HTTPException(status_code=400, detail="Phone number not registered")
    token = crete_access_token({"sub": db_user.phone_number})
    return {"access_token": token, "token_type": "bearer"}

@app.get("/view_chat_history/{mobile_number}")
def view_chat_history(mobile_number: str, db: SessionLocal = Depends(get_db), current_user: User = Depends(get_current_user)):
    if current_user.phone_number != mobile_number:
        raise HTTPException(status_code=403, detail="Not authorized to view this chat history")
    for uid, history in messagehistory.items():
        if uid == mobile_number:
            return {"chat_history": history}

@app.get("/profile_management")
def profile_management(current_user: User = Depends(get_current_user)):
    return {
        "user_id": current_user.user_id,
        "username": current_user.username,
        "phone_number": current_user.phone_number
    }

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket, current_user: User = Depends(get_current_user)):
    await websocket.accept()
    username = str(current_user.username)
    mobile_no = str(current_user.phone_number)
    connected_users[mobile_no] = websocket
    messagehistory[mobile_no] = []

    try:
        while True:
            data = await websocket.receive_text()
            messagehistory[mobile_no].append({"from": username, "message": data, "timestamp": datetime.utcnow().isoformat()})
            for uid, user_ws in connected_users.items():
                if uid != mobile_no:
                    await user_ws.send_text(f"User {username} says: {data}")
    except WebSocketDisconnect:
        del connected_users[user_id]
        await websocket.close()
