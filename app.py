import logging
import traceback

from flask_jwt_extended import JWTManager
from flask import Flask, jsonify
from flask_cors import CORS

from core.exceptions import InvalidParameterValue
from core.exceptions import MissingParameterValue
from database.connection import engine
from database.base import Base
from config.app_config import Config
from versions.v1.routes import register_routes

app = Flask(__name__)
CORS(app)

app.config.from_object(Config)
jwt = JWTManager(app)

register_routes(app)

# 1. Create a logger (you can give it a custom name if you like)
logger = logging.getLogger("finder_api")
logger.setLevel(logging.DEBUG)  # Set base level (lowest you'd want to capture)

# 2. Create a handler for error-level logs
error_handler = logging.FileHandler('logs/error.log')
error_handler.setLevel(logging.ERROR)  # Only logs ERROR and above
error_format = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
error_handler.setFormatter(error_format)
logger.addHandler(error_handler)

# 3. Create a handler for general logs
info_handler = logging.FileHandler('logs/general.log')
info_handler.setLevel(logging.INFO)  # Logs INFO, WARNING, ERROR, CRITICAL
info_format = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
info_handler.setFormatter(info_format)
logger.addHandler(info_handler)

# 4. (Optional) If you also want console output:
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.DEBUG)
console_format = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
console_handler.setFormatter(console_format)
logger.addHandler(console_handler)


@app.errorhandler(MissingParameterValue)
@app.errorhandler(InvalidParameterValue)
def handle_exception(e):
    traceback.print_exc()
    return jsonify(
        {
            'status': 'failed',
            "error": str(e),
        }
    ), 400


@app.route('/')
def home():
    return jsonify(
        {
            'status': 'success',
            'msg': "Welcome to the Finder API"
        }
    ), 200


Base.metadata.create_all(bind=engine)

# thread = threading.Thread(target=set_master_list, args=("ghana", ))
# thread.start()

# thread2 = threading.Thread(target=validate_country, args=("ghana", ))
# thread2.start()

if __name__ == '__main__':
    app.run(debug=False, port=5000, threaded=True)
