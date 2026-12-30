#include "nano_alien_identity.h"

#include <string.h>

#include <sodium/crypto_hash_sha256.h>
#include <sodium/crypto_sign.h>
#include <sodium.h>

static const uint8_t ENROLLMENT_DOMAIN[] = "NANO-ALIEN-DEVICE-ENROLLMENT-V1";

esp_err_t nano_alien_identity_generate(nano_alien_identity_keypair_t *out_keypair)
{
    if (out_keypair == NULL) {
        return ESP_ERR_INVALID_ARG;
    }

    memset(out_keypair, 0, sizeof(*out_keypair));
    if (sodium_init() < 0) {
        return ESP_FAIL;
    }

    if (crypto_sign_keypair(out_keypair->public_key, out_keypair->secret_key) != 0) {
        sodium_memzero(out_keypair, sizeof(*out_keypair));
        return ESP_FAIL;
    }

    return ESP_OK;
}

esp_err_t nano_alien_identity_sign_enrollment(
    const nano_alien_identity_keypair_t *keypair,
    const uint8_t challenge[NANO_ALIEN_ENROLLMENT_CHALLENGE_BYTES],
    const char *invitation_token,
    uint8_t signature[NANO_ALIEN_ED25519_SIGNATURE_BYTES])
{
    if (keypair == NULL || challenge == NULL || invitation_token == NULL ||
        signature == NULL) {
        return ESP_ERR_INVALID_ARG;
    }

    const size_t token_length = strnlen(
        invitation_token, NANO_ALIEN_INVITATION_TOKEN_MAX_BYTES + 1);
    if (token_length == 0 || token_length > NANO_ALIEN_INVITATION_TOKEN_MAX_BYTES) {
        return ESP_ERR_INVALID_ARG;
    }

    if (sodium_init() < 0) {
        return ESP_FAIL;
    }

    /*
     * libsodium's Ed25519 secret key stores the public key in its final
     * 32 bytes. Reject a caller-supplied mismatched pair so the public key
     * registered with Overlord is guaranteed to correspond to this signer.
     */
    if (sodium_memcmp(
            keypair->secret_key + crypto_sign_SECRETKEYBYTES -
                crypto_sign_PUBLICKEYBYTES,
            keypair->public_key,
            crypto_sign_PUBLICKEYBYTES) != 0) {
        sodium_memzero(signature, NANO_ALIEN_ED25519_SIGNATURE_BYTES);
        return ESP_ERR_INVALID_ARG;
    }

    uint8_t token_digest[crypto_hash_sha256_BYTES];
    uint8_t message[sizeof(ENROLLMENT_DOMAIN) +
                    NANO_ALIEN_ENROLLMENT_CHALLENGE_BYTES +
                    crypto_hash_sha256_BYTES];
    unsigned long long signature_length = 0;

    if (crypto_hash_sha256(token_digest,
                           (const unsigned char *)invitation_token,
                           (unsigned long long)token_length) != 0) {
        sodium_memzero(token_digest, sizeof(token_digest));
        return ESP_FAIL;
    }

    size_t offset = 0;
    memcpy(message + offset, ENROLLMENT_DOMAIN, sizeof(ENROLLMENT_DOMAIN));
    offset += sizeof(ENROLLMENT_DOMAIN);
    memcpy(message + offset, challenge, NANO_ALIEN_ENROLLMENT_CHALLENGE_BYTES);
    offset += NANO_ALIEN_ENROLLMENT_CHALLENGE_BYTES;
    memcpy(message + offset, token_digest, sizeof(token_digest));

    const int result = crypto_sign_detached(
        signature, &signature_length, message, sizeof(message), keypair->secret_key);

    sodium_memzero(token_digest, sizeof(token_digest));
    sodium_memzero(message, sizeof(message));

    if (result != 0 || signature_length != NANO_ALIEN_ED25519_SIGNATURE_BYTES) {
        sodium_memzero(signature, NANO_ALIEN_ED25519_SIGNATURE_BYTES);
        return ESP_FAIL;
    }

    return ESP_OK;
}

void nano_alien_identity_clear(nano_alien_identity_keypair_t *keypair)
{
    if (keypair != NULL) {
        sodium_memzero(keypair, sizeof(*keypair));
    }
}
