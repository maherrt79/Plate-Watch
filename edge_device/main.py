import argparse
import logging
import os
import signal
import sys
import warnings

import yaml

EDGE_ROOT = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CONFIG_PATH = os.path.join(EDGE_ROOT, "config", "device_config.yaml")
if EDGE_ROOT not in sys.path:
    sys.path.insert(0, EDGE_ROOT)

# Suppress Paddle/Ccache warnings
warnings.filterwarnings("ignore", category=UserWarning, module="paddle")
os.environ['PADDLE_NO_LOGGING'] = '1'

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)],
    force=True,
)
logger = logging.getLogger(__name__)

from core.video_processor import MockVideoProcessor  # noqa: E402
from transmission.cloud_client import CloudClient  # noqa: E402

logging.getLogger().setLevel(logging.INFO)
if not logging.getLogger().handlers:
    logging.getLogger().addHandler(logging.StreamHandler(sys.stdout))


def resolve_config_path(path=None):
    """Resolve explicit or default config path relative to the edge device root."""
    if path is None:
        return DEFAULT_CONFIG_PATH
    if not os.path.isabs(path) and not os.path.exists(path):
        edge_relative = os.path.join(EDGE_ROOT, path)
        if os.path.exists(edge_relative):
            return edge_relative
    return path


def load_config(path=None):
    config_path = resolve_config_path(path)
    with open(config_path, 'r') as f:
        config = yaml.safe_load(f) or {}

    if os.environ.get("PLATEWATCH_API_ENDPOINT"):
        config['apiEndpoint'] = os.environ["PLATEWATCH_API_ENDPOINT"]
    if os.environ.get("PLATEWATCH_API_KEY"):
        config['apiKey'] = os.environ["PLATEWATCH_API_KEY"]
    if os.environ.get("PLATEWATCH_LOCATION_ID"):
        config['locationId'] = os.environ["PLATEWATCH_LOCATION_ID"]
    if os.environ.get("PLATEWATCH_DEVICE_ID"):
        config['deviceId'] = os.environ["PLATEWATCH_DEVICE_ID"]

    return config


def register_shutdown_handlers(processor):
    """Register a SIGTERM handler that stops the video processor cleanly."""
    previous_sigterm = signal.getsignal(signal.SIGTERM)

    def _handle_sigterm(signum, _frame):
        logger.info("Received signal %s; shutting down cleanly...", signum)
        processor.stop()

    signal.signal(signal.SIGTERM, _handle_sigterm)
    return previous_sigterm


def main():
    parser = argparse.ArgumentParser(description="Plate-Watch Edge Device")
    parser.add_argument("--mode", choices=['camera', 'video', 'mock'], help="Run mode: camera, video, or mock")
    parser.add_argument("--config", default=None, help="Path to device_config.yaml")
    args = parser.parse_args()

    client = None
    previous_sigterm = None
    try:
        config = load_config(args.config)
        logger.info("Loaded configuration for device: %s", config.get('locationId'))

        client = CloudClient(config)

        if args.mode:
            mode_map = {'camera': 'WEBCAM', 'video': 'VIDEO', 'mock': 'MOCK'}
            input_mode = mode_map[args.mode.lower()]
            logger.info("CLI Override: Mode set to %s", input_mode)
        else:
            input_mode = config.get('inputMode', 'MOCK').upper()
            if config.get('simulationMode', False) is True:
                input_mode = 'MOCK'

        logger.info("Starting Edge Device in %s mode", input_mode)

        if input_mode == 'MOCK':
            processor = MockVideoProcessor(config, client)
        else:
            from core.video_processor import RealVideoProcessor

            if input_mode == 'WEBCAM':
                config['cameraSource'] = config.get('webcamIndex', 0)

            processor = RealVideoProcessor(config, client)

        previous_sigterm = register_shutdown_handlers(processor)
        try:
            processor.start()
        except KeyboardInterrupt:
            processor.stop()

    except Exception as exc:
        logger.error("Fatal error: %s", exc)
        sys.exit(1)
    finally:
        if previous_sigterm is not None:
            signal.signal(signal.SIGTERM, previous_sigterm)
        if client is not None:
            client.close()


if __name__ == "__main__":
    main()
