from datetime import datetime
from fastapi import FastAPI, Path, Depends ,HTTPException
from pydantic import BaseModel, Field
from fastapi.responses import HTMLResponse
from sqlalchemy import DateTime, func, String, Float, select
from sqlalchemy.ext.asyncio import create_async_engine ,async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# 导入异步上下文管理器装饰器（必须）
from contextlib import asynccontextmanager


# 装饰器标记：这是一个异步上下文管理器
@asynccontextmanager
async def lifespan(app: FastAPI):
    # ① 启动阶段（等价于原来的 @app.on_event("startup")）
    # 应用启动、接收请求前，先执行建表操作
    await create_table()

    # ② 分割线：yield 是 lifespan 的核心
    # - 执行到 yield 时，应用启动完成，开始处理请求
    # - 应用运行期间，代码停在 yield 处
    # - 应用关闭时，才会执行 yield 后面的代码
    yield

    # ③ 关闭阶段（等价于原来的 @app.on_event("shutdown")）
    # 应用关闭前，释放数据库连接池（避免资源泄漏）
    await async_engine.dispose()


# ④ 绑定 lifespan 到 FastAPI 应用
# 这一步是关键：告诉 FastAPI 使用这个 lifespan 管理生命周期
app = FastAPI(lifespan=lifespan)


@app.get("/", response_class=HTMLResponse)
async def root():
    return '<h1>hello world</h1>'

# 创建异步引擎（确认密码、数据库名等信息正确）
ASYNC_DATABASE_URL = "mysql+aiomysql://root:7890cknzso@localhost:3306/fastapi_first?charset=utf8mb4"
async_engine = create_async_engine(
    ASYNC_DATABASE_URL,
    echo=True,  # 开启 echo 可在控制台看到执行的 SQL，方便排查
    pool_size=10,
    max_overflow=20
)

# 定义模型基类（修正字段定义方式）
class Base(DeclarativeBase):
    # 注意：字段要定义在基类中，且语法必须规范
    __abstract__ = True  # 标记为抽象基类，不会生成单独的表
    create_time: Mapped[datetime] = mapped_column(
        DateTime,
        insert_default=func.now(),
        default=func.now(),  # 修复：func.now() 加括号
        comment="创建时间"
    )
    update_time: Mapped[datetime] = mapped_column(
        DateTime,
        insert_default=func.now(),
        default=func.now(),  # 修复：func.now() 加括号
        onupdate=func.now(),
        comment="更新时间"
    )

# 定义 Book 表模型（继承修正后的 Base）
class Book(Base):
    __tablename__ = "book"  # 表名
    id: Mapped[int] = mapped_column(primary_key=True, comment="书籍id")
    bookname: Mapped[str] = mapped_column(String(255), comment="书籍名称")
    author: Mapped[str] = mapped_column(String(255), comment="作者")
    price: Mapped[float] = mapped_column(Float, comment="价格")
    publisher: Mapped[str] = mapped_column(String(255), comment="出版社")

# 建表函数
async def create_table():
    async with async_engine.begin() as conn:
        # 修复：run_sync 接收的是函数，Base.metadata.create_all 要传参 bind=conn.sync_engine
        await conn.run_sync(Base.metadata.create_all)

# 新增：创建异步会话工厂（用于生成数据库会话）
AsyncSessionLocal = async_sessionmaker(
    bind=async_engine, # 绑定引擎
    class_=AsyncSession, # 指定异步会话类
    expire_on_commit=False  # 设置 False，避免每个请求都自动提交事务
)

#依赖项
async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session   # 返回数据库会话
            await session.commit() # 提交事务

        except Exception as e:
            await session.rollback() # 回滚事务
            raise e

        finally:
            await session.close()

 #查询所有数据
@app.get("/book/books")
async def get_books(db: AsyncSession = Depends(get_db)):
    # result= await db.execute(select(Book)) # 查询所有
    # books = result.scalars().all() # 返回所有结果
    # books = result.scalars().first() # 返回第一个结果
    books=await db.get(Book ,2) # 通过id查询
    return books

# 查询指定数据，通过id指定查询
# @app.get("/book/{book_id}")
# async def get_book(book_id: int = Path(..., title="书籍id") ,db: AsyncSession = Depends(get_db)):
#     result= await db.execute(select(Book).where(Book.id == book_id)) #通过id指定查询
#     book=result.scalar_one_or_none()
#     return book

#模糊查询
# @app.get("/book/name")
# async def get_book_by_name(db: AsyncSession = Depends(get_db)):
#     result=await db.execute(select(Book).where((Book.author.like("曹%")) & (Book.price>100)))
#     book=result.scalars().all()
#     return book

# 分页功能
# @app.get("/book/page")
#
# async def get_book_by_page(
#         page: int =1,
#         page_size: int =3,
#         db: AsyncSession = Depends(get_db)
# ):
#     skip = (page - 1) * page_size
#     result = select(Book).offset(skip).limit(page_size)
#     book = await db.execute(result)
#     book = book.scalars().all()
#     return book
# 添加数据

#  定义数据模型
# class bookbase(BaseModel):
#     id: int
#     bookname: str
#     author: str
#     price: float
#     publisher: str
# @app.post("/book/add")

#  添加数据
# async def add_book(book: bookbase,db:AsyncSession = Depends(get_db)):
#     book_obj=Book(**book.model_dump())
#     db.add(book_obj)
#     await db.commit()
#     await db.refresh(book_obj)
#     return {"code": 200, "msg": "添加成功", "data": book_obj}

# #   更新操作 先查再改
# class bookupdate(BaseModel):
#     bookname: str
#     author: str
#     price: float
#     publisher: str
#
# @app.put("/book/update/{book_id}")
# async def book_update(book_id :int ,bu:bookupdate, db: AsyncSession = Depends(get_db)):
#     book =await db.get(Book, book_id)
#     if book is None:
#         raise HTTPException(status_code=404, detail="Book not found")
#     book.bookname = bu.bookname
#     book.author = bu.author
#     book.price = bu.price
#     book.publisher = bu.publisher
#     await db.commit()
#     await db.refresh(book)
#     return {"code": 200, "msg": "更新成功", "data": book}
#
# # 删除操作 先查再删
# @app.delete("/book/delete/{book_id}")
# async def book_delete(book_id:int, db:AsyncSession=Depends(get_db)):
#     book =await db.get(Book, book_id)
#     if book is None:
#         raise HTTPException(status_code=404, detail="Book not found")
#     await db.delete(book)
#     await db.commit()
#     return {"code": 200, "msg": "删除成功", "data": book}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
