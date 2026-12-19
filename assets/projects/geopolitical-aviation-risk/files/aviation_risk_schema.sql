-- Geopolitical Aviation Risk & Impact System (Sample Schema & Analytical Query)
-- Author: Aman Kesarwani (Dataloom)

CREATE TABLE IF NOT EXISTS aviation_corridors (
    corridor_id INT PRIMARY KEY AUTO_INCREMENT,
    region VARCHAR(80) NOT NULL,
    origin_iata CHAR(3) NOT NULL,
    dest_iata CHAR(3) NOT NULL,
    baseline_distance_km INT NOT NULL
);

CREATE TABLE IF NOT EXISTS disruption_events (
    event_id INT PRIMARY KEY AUTO_INCREMENT,
    corridor_id INT NOT NULL,
    event_date DATE NOT NULL,
    reroute_distance_km INT NOT NULL,
    fuel_surcharge_usd DECIMAL(10, 2) NOT NULL,
    delay_minutes INT NOT NULL,
    FOREIGN KEY (corridor_id) REFERENCES aviation_corridors(corridor_id)
);

-- Benchmark rolling 7-day fuel surcharge & distance delta using CTEs & Window Functions
WITH corridor_metrics AS (
    SELECT
        c.region,
        c.origin_iata,
        c.dest_iata,
        d.event_date,
        (d.reroute_distance_km - c.baseline_distance_km) AS extra_km,
        d.fuel_surcharge_usd,
        AVG(d.fuel_surcharge_usd) OVER (
            PARTITION BY c.corridor_id
            ORDER BY d.event_date
            ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
        ) AS rolling_7d_surcharge
    FROM disruption_events d
    JOIN aviation_corridors c ON c.corridor_id = d.corridor_id
)
SELECT *
FROM corridor_metrics
ORDER BY event_date DESC, extra_km DESC;
