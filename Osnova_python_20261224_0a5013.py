"""
Генератор проекта sms_notify (одним файлом).
Запуск: python generate_sms_notify.py
"""
from pathlib import Path

ROOT = Path("sms_notify")
ROOT.mkdir(exist_ok=True)

FILES = {}

FILES["requirements.txt"] = """fastapi==0.115.0
uvicorn[standard]==0.30.6
sqlalchemy==2.0.35
pydantic==2.9.2
pydantic-settings==2.5.2
"""

FILES["config.py"] = '''from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "sqlite:///./sms_notify.db"
    company_name: str = "Мебельная компания"
    sms_provider: str = "console"
    sms_api_key: str = ""
    default_stage_limit_hours: int = 48
    production_manager_phone: str = "+70000000000"

    class Config:
        env_file = ".env"


settings = Settings()
'''

FILES["database.py"] = '''from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from config import settings

engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False} if "sqlite" in settings.database_url else {},
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
'''

FILES["models.py"] = '''from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Boolean, DateTime, ForeignKey, Text, Float
)
from sqlalchemy.orm import relationship
from database import Base


class Client(Base):
    __tablename__ = "clients"
    id = Column(Integer, primary_key=True)
    name = Column(String(200), nullable=True)
    phone = Column(String(30), nullable=False, index=True)
    orders = relationship("Order", back_populates="client")


class Stage(Base):
    __tablename__ = "stages"
    id = Column(Integer, primary_key=True)
    code = Column(String(50), unique=True, nullable=False)
    name = Column(String(200), nullable=False)
    order_index = Column(Integer, nullable=False, default=0)
    sms_template = Column(Text, nullable=True)
    sms_enabled = Column(Boolean, default=True)
    limit_hours = Column(Integer, nullable=True)
    requires_payment = Column(Boolean, default=False)
    is_active = Column(Boolean, default=True)
    stage_history = relationship("OrderStageHistory", back_populates="stage")


class Order(Base):
    __tablename__ = "orders"
    id = Column(Integer, primary_key=True)
    number = Column(String(50), unique=True, nullable=False, index=True)
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False)
    current_stage_id = Column(Integer, ForeignKey("stages.id"), nullable=True)
    current_stage_started_at = Column(DateTime, nullable=True)
    payment_received = Column(Boolean, default=False)
    payment_amount = Column(Float, default=0.0)
    payment_received_at = Column(DateTime, nullable=True)
    payment_required_amount = Column(Float, default=0.0)
    is_cancelled = Column(Boolean, default=False)
    cancelled_at = Column(DateTime, nullable=True)
    cancel_reason = Column(Text, nullable=True)
    planned_ready_date = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    client = relationship("Client", back_populates="orders")
    current_stage = relationship("Stage")
    history = relationship("OrderStageHistory", back_populates="order",
                           order_by="OrderStageHistory.changed_at")
    sms_logs = relationship("SmsLog", back_populates="order",
                            order_by="SmsLog.sent_at")


class OrderStageHistory(Base):
    __tablename__ = "order_stage_history"
    id = Column(Integer, primary_key=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False)
    stage_id = Column(Integer, ForeignKey("stages.id"), nullable=False)
    changed_at = Column(DateTime, default=datetime.utcnow)
    changed_by = Column(String(100), nullable=True)
    is_current = Column(Boolean, default=True)
    is_revert = Column(Boolean, default=False)
    revert_reason = Column(Text, nullable=True)
    order = relationship("Order", back_populates="history")
    stage = relationship("Stage", back_populates="stage_history")


class SmsLog(Base):
    __tablename__ = "sms_logs"
    id = Column(Integer, primary_key=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=True)
    phone = Column(String(30), nullable=False)
    message = Column(Text, nullable=False)
    stage_code = Column(String(50), nullable=True)
    is_manual = Column(Boolean, default=False)
    sent_at = Column(DateTime, default=datetime.utcnow)
    delivery_status = Column(String(30), default="sent")
    error = Column(Text, nullable=True)
    provider_message_id = Column(String(100), nullable=True)
    order = relationship("Order", back_populates="sms_logs")
'''

FILES["schemas.py"] = '''from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel


class ClientBase(BaseModel):
    name: Optional[str] = None
    phone: str


class ClientCreate(ClientBase):
    pass


class ClientOut(ClientBase):
    id: int

    class Config:
        from_attributes = True


class StageBase(BaseModel):
    code: str
    name: str
    order_index: int = 0
    sms_template: Optional[str] = None
    sms_enabled: bool = True
    limit_hours: Optional[int] = None
    requires_payment: bool = False
    is_active: bool = True


class StageCreate(StageBase):
    pass


class StageUpdate(BaseModel):
    name: Optional[str] = None
    order_index: Optional[int] = None
    sms_template: Optional[str] = None
    sms_enabled: Optional[bool] = None
    limit_hours: Optional[int] = None
    requires_payment: Optional[bool] = None
    is_active: Optional[bool] = None


class StageOut(StageBase):
    id: int

    class Config:
        from_attributes = True


class OrderCreate(BaseModel):
    number: str
    client_id: int
    payment_required_amount: float = 0.0
    planned_ready_date: Optional[datetime] = None


class PaymentUpdate(BaseModel):
    amount: float
    paid: bool = True


class StatusChangeRequest(BaseModel):
    stage_code: str
    changed_by: Optional[str] = "system"
    comment: Optional[str] = None


class RevertRequest(BaseModel):
    to_stage_code: str
    reason: str
    changed_by: Optional[str] = "system"


class CancelRequest(BaseModel):
    reason: str
    changed_by: Optional[str] = "system"


class ManualSmsRequest(BaseModel):
    message: str


class DelayRequest(BaseModel):
    reason: str
    new_ready_date: Optional[datetime] = None


class SmsLogOut(BaseModel):
    id: int
    phone: str
    message: str
    stage_code: Optional[str]
    is_manual: bool
    sent_at: datetime
    delivery_status: str
    error: Optional[str]

    class Config:
        from_attributes = True


class HistoryOut(BaseModel):
    id: int
    stage_id: int
    changed_at: datetime
    changed_by: Optional[str]
    is_current: bool
    is_revert: bool
    revert_reason: Optional[str]

    class Config:
        from_attributes = True


class OrderOut(BaseModel):
    id: int
    number: str
    client: ClientOut
    current_stage: Optional[StageOut]
    current_stage_started_at: Optional[datetime]
    payment_received: bool
    payment_amount: float
    payment_required_amount: float
    is_cancelled: bool
    planned_ready_date: Optional[datetime]
    created_at: datetime
    history: List[HistoryOut] = []
    sms_logs: List[SmsLogOut] = []

    class Config:
        from_attributes = True
'''

FILES["sms_provider.py"] = '''import logging
from abc import ABC, abstractmethod
from typing import Tuple

logger = logging.getLogger("sms")


class SmsProvider(ABC):
    @abstractmethod
    def send(self, phone: str, message: str) -> Tuple[bool, str | None, str | None]:
        ...


class ConsoleSmsProvider(SmsProvider):
    def send(self, phone: str, message: str):
        logger.info("[SMS -> %s] %s", phone, message)
        print(f"[SMS -> {phone}] {message}")
        return True, "console-msg", None


class SmsRuProvider(SmsProvider):
    def __init__(self, api_key: str):
        self.api_key = api_key

    def send(self, phone: str, message: str):
        try:
            import urllib.request, urllib.parse, json
            params = urllib.parse.urlencode({
                "api_id": self.api_key, "to": phone,
                "msg": message, "json": 1,
            })
            url = f"https://sms.ru/sms/send?{params}"
            with urllib.request.urlopen(url, timeout=15) as resp:
                data = json.loads(resp.read().decode())
            if data.get("status") == "OK":
                sms_info = data.get("sms", {}).get(phone, {})
                return True, sms_info.get("sms_id"), None
            return False, None, str(data)
        except Exception as e:
            return False, None, str(e)


def get_provider() -> SmsProvider:
    from config import settings
    if settings.sms_provider == "smsru" and settings.sms_api_key:
        return SmsRuProvider(settings.sms_api_key)
    return ConsoleSmsProvider()
'''

FILES["services.py"] = '''import logging
from datetime import datetime, timedelta
from typing import Optional
from sqlalchemy.orm import Session

from config import settings
from models import Client, Order, Stage, OrderStageHistory, SmsLog
from sms_provider import get_provider

logger = logging.getLogger("services")
provider = get_provider()


def render_template(template: str, order: Order, stage: Optional[Stage] = None) -> str:
    client_name = order.client.name or "клиент"
    status_name = stage.name if stage else (order.current_stage.name if order.current_stage else "")
    return (template
            .replace("[Имя]", client_name)
            .replace("[Номер]", order.number)
            .replace("[Компания]", settings.company_name)
            .replace("[Статус]", status_name))


def send_sms(db: Session, order: Order, message: str,
             stage_code: Optional[str] = None,
             is_manual: bool = False) -> SmsLog:
    phone = order.client.phone
    log = SmsLog(order_id=order.id, phone=phone, message=message,
                 stage_code=stage_code, is_manual=is_manual,
                 sent_at=datetime.utcnow())
    db.add(log)
    db.flush()
    if order.is_cancelled and not is_manual:
        log.delivery_status = "failed"
        log.error = "Заказ отменён — автоматические уведомления отключены"
        db.commit()
        return log
    ok, msg_id, err = provider.send(phone, message)
    log.provider_message_id = msg_id
    if ok:
        log.delivery_status = "sent"
    else:
        log.delivery_status = "failed"
        log.error = err
    db.commit()
    return log


def get_stage_by_code(db: Session, code: str) -> Optional[Stage]:
    return db.query(Stage).filter(Stage.code == code, Stage.is_active == True).first()


def _should_send_sms_for_stage(db: Session, order: Order, stage: Stage) -> bool:
    if not stage.sms_enabled or not stage.sms_template:
        return False
    existing = (db.query(SmsLog)
                .filter(SmsLog.order_id == order.id,
                        SmsLog.stage_code == stage.code,
                        SmsLog.is_manual == False,
                        SmsLog.delivery_status.in_(["sent", "delivered"]))
                .first())
    return existing is None


def _check_payment_conditions(order: Order) -> bool:
    if not order.payment_received:
        return False
    if order.payment_required_amount > 0:
        return order.payment_amount >= order.payment_required_amount
    return True


def register_payment(db: Session, order: Order, amount: float, paid: bool = True) -> Order:
    order.payment_amount = amount
    order.payment_received = paid
    if paid and not order.payment_received_at:
        order.payment_received_at = datetime.utcnow()
    db.commit()
    stage = get_stage_by_code(db, "payment_received")
    if stage and _should_send_sms_for_stage(db, order, stage):
        msg = render_template(stage.sms_template, order, stage)
        send_sms(db, order, msg, stage_code=stage.code)
    if paid and _check_payment_conditions(order):
        _auto_start_production_if_ready(db, order)
    return order


def _auto_start_production_if_ready(db: Session, order: Order):
    if order.is_cancelled:
        return
    start_stage = (db.query(Stage)
                   .filter(Stage.is_active == True, Stage.requires_payment == True)
                   .order_by(Stage.order_index).first())
    if not start_stage:
        return
    if order.current_stage_id == start_stage.id:
        return
    change_status(db, order, start_stage.code, changed_by="auto")


def change_status(db: Session, order: Order, stage_code: str,
                  changed_by: str = "system", comment: Optional[str] = None) -> Order:
    if order.is_cancelled:
        raise ValueError("Нельзя менять статус отменённого заказа")
    stage = get_stage_by_code(db, stage_code)
    if not stage:
        raise ValueError(f"Этап '{stage_code}' не найден или отключён")
    if order.current_stage_id == stage.id:
        return order
    if stage.requires_payment and not _check_payment_conditions(order):
        raise ValueError("Заказ не соответствует условиям оплаты для запуска в производство")
    current = (db.query(OrderStageHistory)
               .filter(OrderStageHistory.order_id == order.id,
                       OrderStageHistory.is_current == True).first())
    if current:
        current.is_current = False
    history = OrderStageHistory(order_id=order.id, stage_id=stage.id,
                                changed_at=datetime.utcnow(),
                                changed_by=changed_by, is_current=True)
    db.add(history)
    order.current_stage_id = stage.id
    order.current_stage_started_at = datetime.utcnow()
    order.updated_at = datetime.utcnow()
    db.commit()
    if _should_send_sms_for_stage(db, order, stage):
        msg = render_template(stage.sms_template, order, stage)
        send_sms(db, order, msg, stage_code=stage.code)
    return order


def revert_stage(db: Session, order: Order, to_stage_code: str,
                 reason: str, changed_by: str = "system") -> Order:
    if order.is_cancelled:
        raise ValueError("Нельзя менять статус отменённого заказа")
    stage = get_stage_by_code(db, to_stage_code)
    if not stage:
        raise ValueError(f"Этап '{to_stage_code}' не найден")
    current = (db.query(OrderStageHistory)
               .filter(OrderStageHistory.order_id == order.id,
                       OrderStageHistory.is_current == True).first())
    if current:
        current.is_current = False
    history = OrderStageHistory(order_id=order.id, stage_id=stage.id,
                                changed_at=datetime.utcnow(),
                                changed_by=changed_by, is_current=True,
                                is_revert=True, revert_reason=reason)
    db.add(history)
    order.current_stage_id = stage.id
    order.current_stage_started_at = datetime.utcnow()
    order.updated_at = datetime.utcnow()
    db.commit()
    return order


def cancel_order(db: Session, order: Order, reason: str,
                 changed_by: str = "system") -> Order:
    order.is_cancelled = True
    order.cancelled_at = datetime.utcnow()
    order.cancel_reason = reason
    db.commit()
    return order


def manual_sms(db: Session, order: Order, message: str) -> SmsLog:
    return send_sms(db, order, message, stage_code=None, is_manual=True)


def delay_order(db: Session, order: Order, reason: str,
                new_ready_date: Optional[datetime] = None) -> Order:
    if new_ready_date:
        order.planned_ready_date = new_ready_date
    db.commit()
    text = f"Здравствуйте, {order.client.name or 'клиент'}! " \\
           f"По заказу №{order.number} произошла задержка. Причина: {reason}."
    if new_ready_date:
        text += f" Новая планируемая дата готовности: {new_ready_date:%d.%m.%Y}."
    send_sms(db, order, text, stage_code="delay", is_manual=False)
    return order


def check_stage_deadlines(db: Session) -> list[dict]:
    now = datetime.utcnow()
    overdue = []
    orders = (db.query(Order)
              .filter(Order.is_cancelled == False,
                      Order.current_stage_id != None,
                      Order.current_stage_started_at != None).all())
    for order in orders:
        stage = order.current_stage
        limit = stage.limit_hours or settings.default_stage_limit_hours
        if limit <= 0:
            continue
        deadline = order.current_stage_started_at + timedelta(hours=limit)
        if now > deadline:
            overdue.append({
                "order_number": order.number,
                "stage": stage.name,
                "hours_overdue": round((now - deadline).total_seconds() / 3600, 1),
            })
            try:
                provider.send(settings.production_manager_phone,
                              f"Просрочка: заказ №{order.number} на этапе «{stage.name}» более {limit} ч.")
            except Exception as e:
                logger.error("Не удалось уведомить руководителя: %s", e)
    return overdue
'''

FILES["main.py"] = '''import logging
from typing import List
from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db, Base, engine
from models import Client, Order, Stage, SmsLog
from schemas import (
    ClientCreate, ClientOut, StageCreate, StageUpdate, StageOut,
    OrderCreate, OrderOut, PaymentUpdate, StatusChangeRequest,
    RevertRequest, CancelRequest, ManualSmsRequest, DelayRequest,
)
import services

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("app")
Base.metadata.create_all(bind=engine)

app = FastAPI(title="SMS-оповещение клиентов мебельного производства", version="1.0.0")


@app.post("/clients", response_model=ClientOut, tags=["Клиенты"])
def create_client(payload: ClientCreate, db: Session = Depends(get_db)):
    client = Client(name=payload.name, phone=payload.phone)
    db.add(client); db.commit(); db.refresh(client)
    return client


@app.get("/clients", response_model=List[ClientOut], tags=["Клиенты"])
def list_clients(db: Session = Depends(get_db)):
    return db.query(Client).all()


@app.post("/stages", response_model=StageOut, tags=["Этапы"])
def create_stage(payload: StageCreate, db: Session = Depends(get_db)):
    if db.query(Stage).filter(Stage.code == payload.code).first():
        raise HTTPException(400, "Этап с таким кодом уже существует")
    stage = Stage(**payload.model_dump())
    db.add(stage); db.commit(); db.refresh(stage)
    return stage


@app.get("/stages", response_model=List[StageOut], tags=["Этапы"])
def list_stages(db: Session = Depends(get_db)):
    return db.query(Stage).order_by(Stage.order_index).all()


@app.patch("/stages/{stage_id}", response_model=StageOut, tags=["Этапы"])
def update_stage(stage_id: int, payload: StageUpdate, db: Session = Depends(get_db)):
    stage = db.query(Stage).get(stage_id)
    if not stage:
        raise HTTPException(404, "Этап не найден")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(stage, k, v)
    db.commit(); db.refresh(stage)
    return stage


@app.delete("/stages/{stage_id}", tags=["Этапы"])
def disable_stage(stage_id: int, db: Session = Depends(get_db)):
    stage = db.query(Stage).get(stage_id)
    if not stage:
        raise HTTPException(404, "Этап не найден")
    stage.is_active = False; db.commit()
    return {"ok": True}


@app.post("/orders", response_model=OrderOut, tags=["Заказы"])
def create_order(payload: OrderCreate, db: Session = Depends(get_db)):
    client = db.query(Client).get(payload.client_id)
    if not client:
        raise HTTPException(404, "Клиент не найден")
    order = Order(number=payload.number, client_id=payload.client_id,
                  payment_required_amount=payload.payment_required_amount,
                  planned_ready_date=payload.planned_ready_date)
    db.add(order); db.commit(); db.refresh(order)
    return order


@app.get("/orders", response_model=List[OrderOut], tags=["Заказы"])
def list_orders(db: Session = Depends(get_db)):
    return db.query(Order).all()


@app.get("/orders/{order_id}", response_model=OrderOut, tags=["Заказы"])
def get_order(order_id: int, db: Session = Depends(get_db)):
    order = db.query(Order).get(order_id)
    if not order:
        raise HTTPException(404, "Заказ не найден")
    return order


@app.post("/orders/{order_id}/payment", response_model=OrderOut, tags=["Заказы"])
def register_payment(order_id: int, payload: PaymentUpdate, db: Session = Depends(get_db)):
    order = db.query(Order).get(order_id)
    if not order:
        raise HTTPException(404, "Заказ не найден")
    return services.register_payment(db, order, payload.amount, payload.paid)


@app.post("/orders/{order_id}/status", response_model=OrderOut, tags=["Заказы"])
def change_status(order_id: int, payload: StatusChangeRequest, db: Session = Depends(get_db)):
    order = db.query(Order).get(order_id)
    if not order:
        raise HTTPException(404, "Заказ не найден")
    try:
        return services.change_status(db, order, payload.stage_code, payload.changed_by)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/orders/{order_id}/revert", response_model=OrderOut, tags=["Заказы"])
def revert_status(order_id: int, payload: RevertRequest, db: Session = Depends(get_db)):
    order = db.query(Order).get(order_id)
    if not order:
        raise HTTPException(404, "Заказ не найден")
    try:
        return services.revert_stage(db, order, payload.to_stage_code,
                                     payload.reason, payload.changed_by)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/orders/{order_id}/cancel", response_model=OrderOut, tags=["Заказы"])
def cancel_order(order_id: int, payload: CancelRequest, db: Session = Depends(get_db)):
    order = db.query(Order).get(order_id)
    if not order:
        raise HTTPException(404, "Заказ не найден")
    return services.cancel_order(db, order, payload.reason, payload.changed_by)


@app.post("/orders/{order_id}/sms", tags=["Заказы"])
def send_manual_sms(order_id: int, payload: ManualSmsRequest, db: Session = Depends(get_db)):
    order = db.query(Order).get(order_id)
    if not order:
        raise HTTPException(404, "Заказ не найден")
    log = services.manual_sms(db, order, payload.message)
    return {"ok": log.delivery_status == "sent", "sms_log_id": log.id}


@app.post("/orders/{order_id}/delay", response_model=OrderOut, tags=["Заказы"])
def delay_order(order_id: int, payload: DelayRequest, db: Session = Depends(get_db)):
    order = db.query(Order).get(order_id)
    if not order:
        raise HTTPException(404, "Заказ не найден")
    return services.delay_order(db, order, payload.reason, payload.new_ready_date)


@app.get("/orders/{order_id}/sms", tags=["Заказы"])
def order_sms_history(order_id: int, db: Session = Depends(get_db)):
    logs = db.query(SmsLog).filter(SmsLog.order_id == order_id).all()
    return [
        {"id": l.id, "phone": l.phone, "message": l.message,
         "stage_code": l.stage_code, "is_manual": l.is_manual,
         "sent_at": l.sent_at, "delivery_status": l.delivery_status,
         "error": l.error}
        for l in logs
    ]


@app.get("/maintenance/check-deadlines", tags=["Обслуживание"])
def check_deadlines(db: Session = Depends(get_db)):
    return services.check_stage_deadlines(db)
'''

FILES["seed.py"] = '''from database import SessionLocal, Base, engine
from models import Stage, Client, Order

Base.metadata.create_all(bind=engine)

STAGES = [
    ("payment_received", "Оплата получена", 0,
     "Здравствуйте, [Имя]! Оплата по заказу №[Номер] получена. Благодарим за заказ!", False, 24),
    ("production_started", "Передан в производство", 10,
     "Ваш заказ №[Номер] передан в производство. Мы приступили к изготовлению вашей мебели!", True, 24),
    ("designer", "Передан конструктору", 20,
     "Заказ №[Номер] находится в конструкторском отделе. Подготавливаем техническую документацию.", False, 48),
    ("design_done", "Проектирование завершено", 30,
     "Заказ №[Номер]: проектирование завершено, передаём в снабжение.", False, 24),
    ("supply", "Передан в снабжение", 40,
     "По заказу №[Номер] ведётся комплектация и закупка необходимых материалов.", False, 48),
    ("materials_ordered", "Материалы заказаны", 50,
     "Заказ №[Номер]: материалы заказаны у поставщиков.", False, 72),
    ("waiting_material", "Ожидание материала", 60,
     "Заказ №[Номер] находится на этапе ожидания материалов. После их поступления производство продолжится.", False, 72),
    ("material_received", "Материал получен", 70,
     "Заказ №[Номер]: материалы поступили на производство.", False, 24),
    ("cutting", "Распил", 80,
     "Заказ №[Номер]: мебель проходит этап распила деталей.", False, 24),
    ("edge_banding", "Кромка", 90,
     "Заказ №[Номер]: детали проходят обработку кромки.", False, 24),
    ("drilling", "Присадка", 100,
     "Заказ №[Номер]: выполняется присадка деталей под крепёж и фурнитуру.", False, 24),
    ("processing", "Обработка", 110,
     "Заказ №[Номер]: детали проходят завершающую производственную обработку.", False, 24),
    ("packing", "Упаковка", 120,
     "Заказ №[Номер] успешно изготовлен и находится на этапе упаковки.", False, 24),
    ("ready_for_delivery", "Готов к доставке", 130,
     "Ваш заказ №[Номер] готов! В ближайшее время с вами свяжется менеджер для согласования доставки.", False, 24),
    ("in_delivery", "Передан в доставку", 140,
     "Ваш заказ №[Номер] передан в доставку. Ожидайте звонка для согласования времени получения.", False, 48),
    ("delivered", "Доставлен клиенту", 150,
     "Ваш заказ №[Номер] доставлен. Благодарим, что выбрали нашу компанию!", False, 0),
]


def main():
    db = SessionLocal()
    try:
        for code, name, idx, tpl, req_pay, limit in STAGES:
            if not db.query(Stage).filter(Stage.code == code).first():
                db.add(Stage(code=code, name=name, order_index=idx,
                             sms_template=tpl, sms_enabled=True,
                             requires_payment=req_pay, limit_hours=limit,
                             is_active=True))
        db.commit()
        print(f"Создано этапов: {db.query(Stage).count()}")
        if not db.query(Client).first():
            client = Client(name="Иван Иванов", phone="+79990001122")
            db.add(client); db.commit(); db.refresh(client)
            order = Order(number="1258", client_id=client.id,
                          payment_required_amount=50000.0)
            db.add(order); db.commit()
            print(f"Демо-заказ №{order.number} создан (клиент id={client.id})")
    finally:
        db.close()


if __name__ == "__main__":
    main()
'''

FILES[".gitignore"] = """__pycache__/
*.pyc
*.db
.env
venv/
.venv/
"""

FILES[".env.example"] = """DATABASE_URL=sqlite:///./sms_notify.db
COMPANY_NAME=Мебельная компания
SMS_PROVIDER=console
SMS_API_KEY=
DEFAULT_STAGE_LIMIT_HOURS=48
PRODUCTION_MANAGER_PHONE=+70000000000
"""

FILES["README.md"] = '''# Автоматизированная система SMS-оповещения клиентов

Реализация ТЗ: уведомления о статусе заказа на мебельном производстве.

## Установка и запуск

```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\\Scripts\\activate
pip install -r requirements.txt

python seed.py                    # создать БД, этапы, демо-данные
uvicorn main:app --reload         # запустить API