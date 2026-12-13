# src/rhosocial/activerecord/backend/impl/mysql/config.py
"""MySQL-specific connection configuration

This module provides MySQL-specific connection configuration classes that extend
the base ConnectionConfig with MySQL-specific parameters and functionality.
"""

from dataclasses import dataclass
from typing import List, Optional, Dict, Any

from rhosocial.activerecord.backend.config import (
    ConnectionConfig,
    ConnectionPoolMixin,
    SSLMixin,
    CharsetMixin,
    TimezoneMixin,
    VersionMixin,
    LoggingMixin,
)


#: Generic SSLMixin fields that mysql-connector-python has no equivalent for.
UNSUPPORTED_SSL_FIELDS = {
    "ssl_mode": "MySQL negotiates TLS implicitly; use tls_versions/ssl_disabled instead",
    "ssl_ciphers": "MySQL uses tls_ciphersuites (a list, e.g. ['TLSv1.3'])",
}


@dataclass
class MySQLConnectionConfig(
    ConnectionConfig, ConnectionPoolMixin, SSLMixin, CharsetMixin, TimezoneMixin, VersionMixin, LoggingMixin
):
    """MySQL connection configuration with MySQL-specific parameters.

    This class extends the base ConnectionConfig with MySQL-specific
    parameters and functionality including connection pooling, SSL,
    character sets, timezone handling, and logging options.
    """

    # MySQL-specific authentication
    auth_plugin: Optional[str] = None

    # MySQL-specific connection options
    autocommit: bool = True
    init_command: Optional[str] = "SET sql_mode='STRICT_TRANS_TABLES'"
    # Connector options that have no generic counterpart.
    connect_timeout: Optional[int] = 10
    use_unicode: bool = True
    sql_mode: Optional[str] = "STRICT_TRANS_TABLES"
    # connect_timeout: int = 10
    # Not all versions of mysql-connector-python support these parameters.
    # read_timeout: int = 30
    # write_timeout: int = 30

    # MySQL-specific flags
    use_pure: bool = True
    get_warnings: bool = False
    ssl_disabled: Optional[bool] = None

    # TLS protocol/cipher selection. mysql-connector-python exposes these
    # directly; the generic ssl_mode/ssl_ciphers fields have no counterpart.
    tls_versions: Optional[List[str]] = None
    tls_ciphersuites: Optional[List[str]] = None

    def validate(self) -> bool:
        """Validate the configuration.

        Raises:
            ValueError: If a generic SSL field is set that mysql-connector-python
                cannot honour. Failing loudly is deliberate: silently ignoring
                it would leave the caller believing a weaker or different TLS
                policy is in effect.
        """
        if self.ssl_mode:
            hint = UNSUPPORTED_SSL_FIELDS["ssl_mode"]
            raise ValueError(f"ssl_mode is not supported by the MySQL backend. {hint}")
        if self.ssl_ciphers:
            hint = UNSUPPORTED_SSL_FIELDS["ssl_ciphers"]
            raise ValueError(f"ssl_ciphers is not supported by the MySQL backend. {hint}")
        return True

    def to_dict(self) -> Dict[str, Any]:
        """Convert config to dictionary, including MySQL-specific parameters."""
        # Get base config
        config_dict = super().to_dict()

        # Add MySQL-specific parameters
        mysql_params = {
            "auth_plugin": self.auth_plugin,
            "autocommit": self.autocommit,
            "init_command": self.init_command,
            # 'connect_timeout': self.connect_timeout,
            # 'read_timeout': self.read_timeout,
            # 'write_timeout': self.write_timeout,
            "use_pure": self.use_pure,
            "get_warnings": self.get_warnings,
            "ssl_disabled": self.ssl_disabled,
            "tls_versions": self.tls_versions,
            "tls_ciphersuites": self.tls_ciphersuites,
        }

        # Only include non-None values
        for key, value in mysql_params.items():
            if value is not None:
                config_dict[key] = value

        return config_dict
