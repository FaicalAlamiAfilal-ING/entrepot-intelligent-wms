"""
Value Object: SensorReading
"""


class SensorReading:
    """
    Value Object: Environmental sensor reading
    
    Captures temperature, humidity, and light at point in time
    """
    
    def __init__(self, temperature: float, humidity: float, luminosity: float):
        """Initialize sensor reading with basic validation"""
        if not -40 <= temperature <= 80:
            raise ValueError(f"Temperature out of sensor range: {temperature}")
        if not 0 <= humidity <= 100:
            raise ValueError(f"Humidity must be 0-100%: {humidity}")
        if luminosity < 0:
            raise ValueError(f"Luminosity cannot be negative: {luminosity}")

        self._temperature = float(temperature)
        self._humidity = float(humidity)
        self._luminosity = float(luminosity)
    
    @property
    def temperature(self) -> float:
        """Temperature in Celsius"""
        return self._temperature
    
    @property
    def humidity(self) -> float:
        """Humidity as percentage (0-100)"""
        return self._humidity
    
    @property
    def luminosity(self) -> float:
        """Luminosity in lux"""
        return self._luminosity
    
    def to_dict(self) -> dict:
        return {
            "temperature": self._temperature,
            "humidity": self._humidity,
            "luminosity": self._luminosity,
        }
    
    def __repr__(self) -> str:
        return f"SensorReading(T={self._temperature}°C, H={self._humidity}%, L={self._luminosity}lux)"
