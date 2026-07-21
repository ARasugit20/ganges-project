//! Thin wrapper around an `ort` ONNX Runtime session for scoring a single
//! sensor reading. If no model file is present at the configured path, the
//! service still starts, and `predict` falls back to a clearly-labeled
//! placeholder score instead of crashing.

use std::path::Path;
use std::sync::Mutex;

use ort::session::Session;
use ort::value::Value;

use crate::reading::SensorReading;

pub const FEATURE_ORDER: [&str; 9] = [
    "ph",
    "do_mg_l",
    "bod_mg_l",
    "cod_mg_l",
    "turbidity_ntu",
    "conductivity_us_cm",
    "nitrate_mg_l",
    "chloride_mg_l",
    "temperature_c",
];

pub struct Model {
    session: Option<Mutex<Session>>,
}

pub struct Prediction {
    pub score: f32,
    pub anomaly: bool,
    pub model_loaded: bool,
}

impl Model {
    /// Attempt to load an ONNX model from `path`. Returns a `Model` with no
    /// session (placeholder mode) if the file is missing or fails to load,
    /// logging the reason rather than panicking.
    pub fn load(path: &str) -> Self {
        if !Path::new(path).exists() {
            eprintln!(
                "[inference] no ONNX model found at {path:?}; serving placeholder scores until one is supplied"
            );
            return Model { session: None };
        }

        match Session::builder().and_then(|b| b.commit_from_file(path)) {
            Ok(session) => {
                eprintln!("[inference] loaded ONNX model from {path:?}");
                Model {
                    session: Some(Mutex::new(session)),
                }
            }
            Err(err) => {
                eprintln!("[inference] failed to load ONNX model at {path:?}: {err}; serving placeholder scores");
                Model { session: None }
            }
        }
    }

    pub fn predict(&self, reading: &SensorReading) -> Result<Prediction, String> {
        let features = reading.as_feature_vec();

        let Some(session_lock) = &self.session else {
            return Ok(placeholder_prediction(reading));
        };

        let mut session = session_lock
            .lock()
            .map_err(|_| "inference session lock was poisoned".to_string())?;

        let input =
            Value::from_array(([1usize, features.len()], features.clone().into_boxed_slice()))
                .map_err(|e| format!("failed to build model input tensor: {e}"))?;

        let outputs = session
            .run(ort::inputs![input].map_err(|e| format!("failed to bind model input: {e}"))?)
            .map_err(|e| format!("model inference failed: {e}"))?;

        let (_, output_data) = outputs[0]
            .try_extract_raw_tensor::<f32>()
            .map_err(|e| format!("failed to read model output: {e}"))?;

        let score = *output_data
            .first()
            .ok_or_else(|| "model returned an empty output tensor".to_string())?;

        Ok(Prediction {
            score,
            anomaly: score > 0.5,
            model_loaded: true,
        })
    }
}

/// Placeholder scoring used only when no ONNX model is loaded. This is a
/// coarse sanity check (not a trained prediction) so the service is still
/// useful for wiring/testing the HTTP contract before a real model exists.
fn placeholder_prediction(reading: &SensorReading) -> Prediction {
    let anomaly = !(6.5..=8.5).contains(&reading.ph)
        || reading.do_mg_l < 4.0
        || reading.bod_mg_l > 30.0
        || reading.turbidity_ntu > 100.0;

    Prediction {
        score: if anomaly { 1.0 } else { 0.0 },
        anomaly,
        model_loaded: false,
    }
}
