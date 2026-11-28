"""
Web page and API that show the meter values
"""
from datetime import datetime
import logging

from flask import Flask, render_template, jsonify, send_from_directory

import config

logger = logging.getLogger(__name__)


def data_age(data):
    """ Seconds since the values were calculated """
    try:
        last_update = datetime.fromisoformat(data.get('last_update', ''))
        return (datetime.now() - last_update).total_seconds()
    except ValueError:
        return 999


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
        data = dict(meter.snapshot())
        data['data_age'] = data_age(data)
        data['is_fresh'] = data['data_age'] < 10
        return jsonify(data)

    @app.route('/api/reset', methods=['POST'])
    def reset_session():
        meter.request_reset()
        logger.info("Reset requested from web")
        return jsonify({
            'status': 'success',
            'message': 'Sent request to session reset'
        })

    @app.route('/api/status')
    def get_status():
        data = meter.snapshot()
        age = data_age(data)
        if age < 5:
            status = 'online'
        elif age < 30:
            status = 'slow'
        else:
            status = 'offline'

        return jsonify({
            'status': status,
            'last_update': data.get('last_update', ''),
            'data_file_exists': config.DATA_FILE.exists()
        })

    @app.route('/api/log')
    def get_log():
        """ログファイルの内容を返す（デバッグ用）"""
        try:
            with open(config.LOG_FILE) as f:
                lines = f.readlines()
            # 最新50行のみ返す
            return jsonify({
                'log_lines': lines[-50:],
                'total_lines': len(lines)
            })
        except FileNotFoundError:
            return jsonify({'log_lines': [], 'total_lines': 0})
        except OSError as e:
            return jsonify({'error': str(e)}), 500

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
