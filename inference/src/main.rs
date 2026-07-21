mod model;
mod reading;

use std::env;
use std::sync::Arc;

use axum::routing::get;
use axum::Router;
use serde::Serialize;

use model::Model;

#[derive(Clone)]
struct AppState {
    model: Arc<Model>,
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
