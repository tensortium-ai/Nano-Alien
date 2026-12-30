#include "nano_alien_enrollment.h"

#include <stdbool.h>
#include <stdio.h>
#include <string.h>

#include <sodium.h>

#include "cJSON.h"
#include "esp_http_client.h"

#define ENROLLMENT_RESPONSE_CAPACITY 1024
#define ENROLLMENT_URL_CAPACITY 256
#define ENROLLMENT_TIMEOUT_MS 10000

typedef struct {
    char body[ENROLLMENT_RESPONSE_CAPACITY];
    size_t length;
    bool overflow;
} response_buffer_t;

static esp_err_t collect_response(esp_http_client_event_t *event)
{
    if (event == NULL || event->user_data == NULL) return ESP_OK;
    response_buffer_t *response = (response_buffer_t *)event->user_data;
    if (event->event_id != HTTP_EVENT_ON_DATA || event->data_len <= 0) {
        return ESP_OK;
    }
    const size_t incoming = (size_t)event->data_len;
    if (incoming >= sizeof(response->body) - response->length) {
        response->overflow = true;
        return ESP_FAIL;
    }
    memcpy(response->body + response->length, event->data, incoming);
    response->length += incoming;
    response->body[response->length] = '\0';
    return ESP_OK;
}

static const char *transport_name(nano_alien_enrollment_transport_t transport)
{
    switch (transport) {
    case NANO_ALIEN_ENROLLMENT_TRANSPORT_WIFI: return "wifi";
    case NANO_ALIEN_ENROLLMENT_TRANSPORT_BLE: return "ble";
    case NANO_ALIEN_ENROLLMENT_TRANSPORT_ETHERNET: return "ethernet";
    case NANO_ALIEN_ENROLLMENT_TRANSPORT_USB: return "usb";
    default: return NULL;
    }
}

static bool valid_base_url(const char *url)
{
    if (url == NULL || strncmp(url, "https://", 8) != 0) return false;
    const size_t length = strnlen(url, ENROLLMENT_URL_CAPACITY);
    if (length < 9 || length >= ENROLLMENT_URL_CAPACITY) return false;
    if (strchr(url, '?') != NULL || strchr(url, '#') != NULL) return false;
    for (size_t i = 0; i < length; ++i) {
        const unsigned char c = (unsigned char)url[i];
        if (c <= 0x20 || c == 0x7f) return false;
    }
    return true;
}

static esp_err_t build_endpoint_url(
    const char *base, const char *path, char output[ENROLLMENT_URL_CAPACITY])
{
    const size_t length = strlen(base);
    const bool trailing_slash = base[length - 1] == '/';
    const int written = snprintf(output, ENROLLMENT_URL_CAPACITY, "%s%s%s",
                                 base, trailing_slash ? "" : "/",
                                 path[0] == '/' ? path + 1 : path);
    return written > 0 && written < ENROLLMENT_URL_CAPACITY
        ? ESP_OK : ESP_ERR_INVALID_SIZE;
}

static esp_err_t post_json(
    const char *url,
    const char *root_ca_pem,
    const char *request_body,
    response_buffer_t *response)
{
    if (url == NULL || root_ca_pem == NULL || request_body == NULL ||
        response == NULL || root_ca_pem[0] == '\0') {
        return ESP_ERR_INVALID_ARG;
    }
    memset(response, 0, sizeof(*response));

    esp_http_client_config_t config = {
        .url = url,
        .cert_pem = root_ca_pem,
        .skip_cert_common_name_check = false,
        .timeout_ms = ENROLLMENT_TIMEOUT_MS,
        .buffer_size = 1024,
        .event_handler = collect_response,
        .user_data = response,
        .keep_alive_enable = false,
        .disable_auto_redirect = true,
    };
    esp_http_client_handle_t client = esp_http_client_init(&config);
    if (client == NULL) return ESP_ERR_NO_MEM;

    esp_err_t err = esp_http_client_set_method(client, HTTP_METHOD_POST);
    if (err == ESP_OK) {
        err = esp_http_client_set_header(client, "Content-Type", "application/json");
    }
    if (err == ESP_OK) {
        err = esp_http_client_set_header(client, "Accept", "application/json");
    }
    if (err == ESP_OK) {
        err = esp_http_client_set_post_field(client, request_body,
                                             (int)strlen(request_body));
    }
    if (err == ESP_OK) err = esp_http_client_perform(client);

    const int status = esp_http_client_get_status_code(client);
    esp_http_client_cleanup(client);

    if (response->overflow) return ESP_ERR_INVALID_SIZE;
    if (err != ESP_OK) return err;
    if (status < 200 || status >= 300 || response->length == 0) {
        return ESP_ERR_INVALID_RESPONSE;
    }
    return ESP_OK;
}

static void secure_delete_request(cJSON *request)
{
    if (request == NULL) return;
    cJSON *token = cJSON_GetObjectItemCaseSensitive(request, "invitation_token");
    if (cJSON_IsString(token) && token->valuestring != NULL) {
        sodium_memzero(token->valuestring, strlen(token->valuestring));
    }
    cJSON_Delete(request);
}

static cJSON *make_challenge_request(
    const char *invitation_token, const char *public_key_b64)
{
    cJSON *body = cJSON_CreateObject();
    if (body == NULL ||
        cJSON_AddStringToObject(body, "invitation_token", invitation_token) == NULL ||
        cJSON_AddStringToObject(body, "public_key", public_key_b64) == NULL) {
        secure_delete_request(body);
        return NULL;
    }
    return body;
}

static cJSON *make_complete_request(
    const char *invitation_token,
    const char *challenge_b64,
    const char *signature_b64,
    const char *hardware_profile_id,
    const char *transport,
    const char *firmware_version)
{
    cJSON *body = cJSON_CreateObject();
    if (body == NULL ||
        cJSON_AddStringToObject(body, "invitation_token", invitation_token) == NULL ||
        cJSON_AddStringToObject(body, "challenge", challenge_b64) == NULL ||
        cJSON_AddStringToObject(body, "signature", signature_b64) == NULL ||
        cJSON_AddStringToObject(body, "hardware_profile_id", hardware_profile_id) == NULL ||
        cJSON_AddStringToObject(body, "transport", transport) == NULL ||
        (firmware_version != NULL &&
         cJSON_AddStringToObject(body, "firmware_version", firmware_version) == NULL)) {
        secure_delete_request(body);
        return NULL;
    }
    return body;
}

static esp_err_t read_json_string(
    const response_buffer_t *response,
    const char *field,
    char *output,
    size_t output_size)
{
    if (response == NULL || field == NULL || output == NULL || output_size == 0) {
        return ESP_ERR_INVALID_ARG;
    }
    cJSON *root = cJSON_ParseWithLength(response->body, response->length);
    if (root == NULL) return ESP_ERR_INVALID_RESPONSE;
    const cJSON *value = cJSON_GetObjectItemCaseSensitive(root, field);
    esp_err_t err = ESP_ERR_INVALID_RESPONSE;
    if (cJSON_IsString(value) && value->valuestring != NULL) {
        const size_t length = strnlen(value->valuestring, output_size);
        if (length > 0 && length < output_size) {
            memcpy(output, value->valuestring, length + 1);
            err = ESP_OK;
        } else {
            err = ESP_ERR_INVALID_SIZE;
        }
    }
    cJSON_Delete(root);
    return err;
}

esp_err_t nano_alien_enrollment_submit(
    const char *server_base_url,
    const char *root_ca_pem,
    const char *invitation_token,
    const nano_alien_identity_keypair_t *keypair,
    const char *hardware_profile_id,
    nano_alien_enrollment_transport_t transport,
    const char *firmware_version,
    char *out_pending_node_id,
    size_t out_pending_node_id_size)
{
    if (!valid_base_url(server_base_url) || root_ca_pem == NULL ||
        invitation_token == NULL || keypair == NULL ||
        hardware_profile_id == NULL || out_pending_node_id == NULL ||
        out_pending_node_id_size < 37) {
        return ESP_ERR_INVALID_ARG;
    }
    const size_t token_length = strnlen(
        invitation_token, NANO_ALIEN_INVITATION_TOKEN_MAX_BYTES + 1);
    const size_t profile_length = strnlen(hardware_profile_id, 101);
    const char *transport_value = transport_name(transport);
    const size_t firmware_length = firmware_version != NULL
        ? strnlen(firmware_version, 81) : 0;
    if (token_length < 32 || token_length > NANO_ALIEN_INVITATION_TOKEN_MAX_BYTES ||
        profile_length == 0 || profile_length > 100 || transport_value == NULL ||
        (firmware_version != NULL &&
         (firmware_length == 0 || firmware_length > 80))) {
        return ESP_ERR_INVALID_ARG;
    }
    out_pending_node_id[0] = '\0';

    char challenge_url[ENROLLMENT_URL_CAPACITY];
    char complete_url[ENROLLMENT_URL_CAPACITY];
    esp_err_t err = build_endpoint_url(
        server_base_url, "/v1/nodes/enrollment/challenge", challenge_url);
    if (err == ESP_OK) {
        err = build_endpoint_url(
            server_base_url, "/v1/nodes/enrollment/complete", complete_url);
    }
    if (err != ESP_OK) return err;

    char public_key_b64[NANO_ALIEN_PUBLIC_KEY_B64_BYTES] = {0};
    err = nano_alien_identity_encode_public_key(
        keypair, public_key_b64, sizeof(public_key_b64));
    if (err != ESP_OK) return err;

    cJSON *challenge_request = make_challenge_request(invitation_token, public_key_b64);
    sodium_memzero(public_key_b64, sizeof(public_key_b64));
    if (challenge_request == NULL) return ESP_ERR_NO_MEM;
    char *challenge_body = cJSON_PrintUnformatted(challenge_request);
    secure_delete_request(challenge_request);
    if (challenge_body == NULL) return ESP_ERR_NO_MEM;

    response_buffer_t challenge_response = {0};
    err = post_json(challenge_url, root_ca_pem, challenge_body, &challenge_response);
    sodium_memzero(challenge_body, strlen(challenge_body));
    cJSON_free(challenge_body);
    if (err != ESP_OK) {
        sodium_memzero(&challenge_response, sizeof(challenge_response));
        return err;
    }

    char challenge_b64[NANO_ALIEN_CHALLENGE_B64_BYTES] = {0};
    err = read_json_string(&challenge_response, "challenge",
                           challenge_b64, sizeof(challenge_b64));
    sodium_memzero(&challenge_response, sizeof(challenge_response));
    if (err != ESP_OK) return err;

    uint8_t challenge[NANO_ALIEN_ENROLLMENT_CHALLENGE_BYTES] = {0};
    uint8_t signature[NANO_ALIEN_ED25519_SIGNATURE_BYTES] = {0};
    char signature_b64[NANO_ALIEN_SIGNATURE_B64_BYTES] = {0};
    err = nano_alien_identity_decode_challenge(challenge_b64, challenge);
    if (err == ESP_OK) {
        err = nano_alien_identity_sign_enrollment(
            keypair, challenge, invitation_token, signature);
    }
    if (err == ESP_OK) {
        err = nano_alien_identity_encode_signature(
            signature, signature_b64, sizeof(signature_b64));
    }
    sodium_memzero(challenge, sizeof(challenge));
    sodium_memzero(signature, sizeof(signature));
    if (err != ESP_OK) {
        sodium_memzero(challenge_b64, sizeof(challenge_b64));
        sodium_memzero(signature_b64, sizeof(signature_b64));
        return err;
    }

    cJSON *complete_request = make_complete_request(
        invitation_token, challenge_b64, signature_b64,
        hardware_profile_id, transport_value, firmware_version);
    sodium_memzero(signature_b64, sizeof(signature_b64));
    if (complete_request == NULL) return ESP_ERR_NO_MEM;
    char *complete_body = cJSON_PrintUnformatted(complete_request);
    secure_delete_request(complete_request);
    sodium_memzero(challenge_b64, sizeof(challenge_b64));
    if (complete_body == NULL) return ESP_ERR_NO_MEM;

    response_buffer_t complete_response = {0};
    err = post_json(complete_url, root_ca_pem, complete_body, &complete_response);
    sodium_memzero(complete_body, strlen(complete_body));
    cJSON_free(complete_body);
    if (err == ESP_OK) {
        char state[32] = {0};
        err = read_json_string(&complete_response, "state", state, sizeof(state));
        if (err == ESP_OK && strcmp(state, "pending_approval") != 0) {
            err = ESP_ERR_INVALID_RESPONSE;
        }
        sodium_memzero(state, sizeof(state));
        if (err == ESP_OK) {
            err = read_json_string(&complete_response, "node_id",
                                   out_pending_node_id, out_pending_node_id_size);
        }
    }
    sodium_memzero(&complete_response, sizeof(complete_response));
    if (err != ESP_OK) out_pending_node_id[0] = '\0';
    return err;
}
