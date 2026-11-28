"""
Web page and API that show the meter values
"""
import logging

from flask import Flask, render_template, jsonify, send_from_directory

import config

logger = logging.getLogger(__name__)


def create_app(meter):
    app = Flask(__name__,
                template_folder=config.TEMPLATE_DIR,
                static_folder=config.TEMPLATE_DIR,
                static_url_path='/static')

    @app.route('/fonts/<path:filename>')
    def serve_fonts(filename):
        return send_from_directory(config.PIC_DIR, filename)

    @app.route('/')
    def index():
        """ main page """
        return render_template('index.html')

    @app.route('/api/data')
    def get_data():
        """ return the latest values """
        return jsonify(meter.snapshot())

    @app.route('/api/reset', methods=['POST'])
    def reset_session():
        meter.request_reset()
        logger.info("Reset requested from web")
        return jsonify({
            'status': 'success',
            'message': 'Sent request to session reset'
        })

    @app.errorhandler(404)
    def page_not_found(e):
        """404エラーハンドラー"""
        return jsonify({'error': 'Page not found'}), 404

    @app.errorhandler(500)
    def internal_server_error(e):
        """500エラーハンドラー"""
        return jsonify({'error': 'Internal server error'}), 500

    return app


def run(meter):
    """ Run the web server (blocks; call it in a thread) """
    logger.info(f"Web server starts on port {config.WEB_PORT}")
    create_app(meter).run(host='0.0.0.0', port=config.WEB_PORT,
                          debug=False, threaded=True, use_reloader=False)
