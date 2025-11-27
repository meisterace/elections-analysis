from .auth_router import auth_bp
from .config_route import config_bp
from .form_router import form_bp
from .report_router import report_bp
from .station_router import station_bp
from .voronoi_router import voronoi_bp
from .webhook_router import webhook_bp
from .division_route import divisions_bp

api_version = "v1"
base_url = f'/{api_version}'


def register_routes(app):
    app.register_blueprint(station_bp, url_prefix=f'{base_url}/station')
    app.register_blueprint(webhook_bp, url_prefix=f'{base_url}/webhook')
    app.register_blueprint(voronoi_bp, url_prefix=f'{base_url}/voronoi')
    app.register_blueprint(report_bp, url_prefix=f'{base_url}/report')
    app.register_blueprint(divisions_bp, url_prefix=f'{base_url}/division')
    app.register_blueprint(config_bp, url_prefix=f'{base_url}/config')
    app.register_blueprint(form_bp, url_prefix=f'{base_url}/form')
    app.register_blueprint(auth_bp, url_prefix=f'{base_url}/auth')
