use serde::Deserialize;

/// A single water quality reading in CPCB-style units.
#[derive(Debug, Deserialize)]
pub struct SensorReading {
    pub station_id: String,
    pub ph: f32,
    pub do_mg_l: f32,
    pub bod_mg_l: f32,
    pub cod_mg_l: f32,
    pub turbidity_ntu: f32,
    pub conductivity_us_cm: f32,
    pub nitrate_mg_l: f32,
    pub chloride_mg_l: f32,
    pub temperature_c: f32,
}

/// Sanity bounds used to reject physically implausible readings. Not
/// sample data -- validation ranges only.
const RANGES: [(&str, f32, f32); 9] = [
    ("ph", 0.0, 14.0),
    ("do_mg_l", 0.0, 20.0),
    ("bod_mg_l", 0.0, 100.0),
    ("cod_mg_l", 0.0, 500.0),
    ("turbidity_ntu", 0.0, 1000.0),
    ("conductivity_us_cm", 0.0, 10000.0),
    ("nitrate_mg_l", 0.0, 100.0),
    ("chloride_mg_l", 0.0, 1000.0),
    ("temperature_c", 0.0, 45.0),
];

impl SensorReading {
    /// Validate all fields are finite and within plausible physical
    /// ranges. Returns a list of human-readable problems, empty if valid.
    pub fn validate(&self) -> Vec<String> {
        let values = self.as_named_values();
        let mut problems = Vec::new();

        for (name, value) in values {
            if !value.is_finite() {
                problems.push(format!("{name} is not a finite number"));
                continue;
            }
            if let Some((_, lo, hi)) = RANGES.iter().find(|(n, _, _)| *n == name) {
                if value < *lo || value > *hi {
                    problems.push(format!("{name}={value} is outside valid range [{lo}, {hi}]"));
                }
            }
        }

        if self.station_id.trim().is_empty() {
            problems.push("station_id must not be empty".to_string());
        }

        problems
    }

    fn as_named_values(&self) -> [(&'static str, f32); 9] {
        [
            ("ph", self.ph),
            ("do_mg_l", self.do_mg_l),
            ("bod_mg_l", self.bod_mg_l),
            ("cod_mg_l", self.cod_mg_l),
            ("turbidity_ntu", self.turbidity_ntu),
            ("conductivity_us_cm", self.conductivity_us_cm),
            ("nitrate_mg_l", self.nitrate_mg_l),
            ("chloride_mg_l", self.chloride_mg_l),
            ("temperature_c", self.temperature_c),
        ]
    }

    pub fn as_feature_vec(&self) -> Vec<f32> {
        self.as_named_values().map(|(_, v)| v).to_vec()
    }
}
