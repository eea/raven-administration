import os
import importlib
import logging

logger = logging.getLogger(__name__)


class Plugins:
    def init_app(self, app):
        plugins_dir = os.path.join(os.path.dirname(__file__), '../plugins')
        if not os.path.isdir(plugins_dir):
            logger.info('No plugins directory found, skipping plugin loading')
            return

        registered = self._registered_ids()

        for name in sorted(os.listdir(plugins_dir)):
            plugin_path = os.path.join(plugins_dir, name)
            init_file = os.path.join(plugin_path, '__init__.py')
            if not os.path.isdir(plugin_path) or not os.path.isfile(init_file):
                continue
            # Only plugins installed through the Plugin Manager (a plugin_registry row)
            # are loaded. A folder left behind by an uninstall, another replica or a
            # checkout shared with another database would otherwise load and
            # self-register, bringing the plugin back.
            if registered is not None and name not in registered:
                logger.warning(f'Plugin folder {name!r} has no plugin_registry row, skipping. '
                               'Install it from the Plugin Manager, or remove the folder.')
                continue
            try:
                module = importlib.import_module(f'plugins.{name}')
                if hasattr(module, 'register'):
                    module.register(app)
                    logger.info(f'Plugin loaded: {name}')
                else:
                    logger.warning(f'Plugin {name} has no register() function, skipping')
            except Exception as e:
                logger.error(f'Failed to load plugin {name}: {e}')

    @staticmethod
    def _registered_ids():
        """Ids in plugin_registry, or None when the registry cannot be read (then every
        folder is loaded, as before)."""
        try:
            from core.database import CursorFromPool
            with CursorFromPool() as cursor:
                cursor.execute("SELECT id FROM plugin_registry")
                return {row['id'] for row in cursor.fetchall()}
        except Exception as e:
            logger.warning(f'Could not read plugin_registry, loading every plugin folder: {e}')
            return None
