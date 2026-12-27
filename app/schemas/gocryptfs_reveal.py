# app/schemas/gocryptfs_reveal.py
# SPDX-License-Identifier: Apache-2.0

from pydantic import BaseModel, ConfigDict, Field


class GocryptfsRevealResponse(BaseModel):
    """
    Response schema containing the decrypted gocryptfs passphrase,
    VersityGW root credentials, and TLS certificate details.
    """

    model_config = ConfigDict(
        extra="forbid",
    )

    gocryptfs_passphrase: str = Field(
        description="Decrypted gocryptfs passphrase.",
    )

    versity_access_key: str = Field(
        description="VersityGW root access key.",
    )

    versity_secret_key: str = Field(
        description="VersityGW root secret key.",
    )

    is_tls_self_signed: bool | None = Field(
        description=(
            "Whether the TLS server certificate is self-signed, or null "
            "if the certificate cannot be read."
        ),
    )

    tls_days_remaining: int | None = Field(
        description=(
            "Whole days until the TLS server certificate expires. "
            "Negative if expired. Null if the certificate cannot be read."
        ),
    )

    tls_fingerprint: str | None = Field(
        description=(
            "SHA-256 fingerprint of the TLS server certificate as "
            "colon-separated hex bytes, or null if the certificate "
            "cannot be read."
        ),
    )
