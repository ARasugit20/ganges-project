mod model;
mod reading;

use std::env;
use std::sync::Arc;

use axum::extract::rejection::JsonRejection;
use axum::extract::State;
use axum::http::StatusCode;
use axum::response::{IntoResponse, Json};
use axum::routing::{get, post};
use axum::Router;
use serde::Serialize;

use model::Model;
use reading::SensorReading;

#[derive(Clone)]
struct AppState {
    model: Arc<Model>,
}

#[derive(Serialize)]
struct ScoreResponse {
    station_id: String,
    score: f32,
    anomaly: bool,
    model_loaded: bool,
}

#[derive(Serialize)]
struct ErrorResponse {
    error: String,
}

#[tokio::main]
async fn main() {
    let model_path = env::var("ONNX_MODEL_PATH").unwrap_or_else(|_| "model.onnx".to_string());
    let bind_addr = env::var("BIND_ADDR").unwrap_or_else(|_| "127.0.0.1:8080".to_string());

    let state = AppState {
        model: Arc::new(Model::load(&model_path)),
    };

    let app = Router::new()
        .route("/health", get(health_handler))
        .route("/score", post(score_handler))
        .with_state(state);

    println!("[inference] listening on {bind_addr}");
    let listener = tokio::net::TcpListener::bind(&bind_addr)
        .await
        .unwrap_or_else(|e| panic!("failed to bind {bind_addr}: {e}"));
    axum::serve(listener, app)
        .await
        .unwrap_or_else(|e| panic!("server error: {e}"));
}

async fn health_handler() -> &'static str {
    "ok"
}

async fn score_handler(
    State(state): State<AppState>,
    payload: Result<Json<SensorReading>, JsonRejection>,
) -> impl IntoResponse {
    let reading = match payload {
        Ok(Json(reading)) => reading,
        Err(rejection) => {
            return (
                StatusCode::BAD_REQUEST,
                Json(ErrorResponse {
                    error: format!("malformed request body: {rejection}"),
                }),
            )
                .into_response();
        }
    };

    let problems = reading.validate();
    if !problems.is_empty() {
        return (
            StatusCode::UNPROCESSABLE_ENTITY,
            Json(ErrorResponse {
                error: format!("invalid reading: {}", problems.join("; ")),
            }),
        )
            .into_response();
    }

    match state.model.predict(&reading) {
        Ok(prediction) => (
            StatusCode::OK,
            Json(ScoreResponse {
                station_id: reading.station_id,
                score: prediction.score,
                anomaly: prediction.anomaly,
                model_loaded: prediction.model_loaded,
            }),
        )
            .into_response(),
        Err(err) => (
            StatusCode::INTERNAL_SERVER_ERROR,
            Json(ErrorResponse {
                error: format!("inference failed: {err}"),
            }),
        )
            .into_response(),
    }
}
