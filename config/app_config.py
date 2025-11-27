import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    JWT_ACCESS_TOKEN_EXPIRES = False
    JWT_SECRET_KEY = "afewgoodmen"

    DEBUG = False
    STORAGE_BUCKET = 'local'


class DevelopmentConfig(Config):
    DEBUG = True
    DB_URI = "sqlite:///finder_dev.db"


class ProductionConfig(Config):
    STORAGE_BUCKET = 'do'

    DB_HOST = os.getenv("FINDER_DB_HOST")
    DB_PORT = os.getenv("FINDER_DB_PORT")
    DB_NAME = os.getenv("FINDER_DB_NAME")
    DB_USER = os.getenv("FINDER_DB_USER")
    DB_USER_PASSWORD = os.getenv("FINDER_DB_USER_PASSWORD")
    DB_URI = f'mysql+pymysql://{DB_USER}:{DB_USER_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}'

    BUCKET_REGION = os.getenv("FINDER_BUCKET_REGION")
    BUCKET_NAME = os.getenv("FINDER_BUCKET_NAME")
    BUCKET_ACCESS_KEY_ID = os.getenv("FINDER_BUCKET_ACCESS_KEY_ID")
    BUCKET_ACCESS_KEY = os.getenv("FINDER_BUCKET_ACCESS_KEY")
    BUCKET_URL = f'https://{BUCKET_REGION}.digitaloceanspaces.com'


def get_config():
    env = os.getenv('FINDER_APP_ENV', 'development').lower()
    if env == 'development':
        return DevelopmentConfig()
    else:
        return ProductionConfig()
