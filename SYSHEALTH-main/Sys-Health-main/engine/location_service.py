"""
SysHealth+ v3.0 — GPS-Based Brand Service Center Detection
Detects device brand via WMI and uses IP-based geolocation to find nearby service centers.
"""

import platform
import requests
import json
import urllib.parse

class LocationService:
    def __init__(self):
        self.brand = self._detect_brand()
        self.location = None
        self.google_maps_url = ""

    def _detect_brand(self) -> str:
        brand = "Unknown"
        if platform.system() == "Windows":
            try:
                import wmi
                w = wmi.WMI()
                sys_info = w.Win32_ComputerSystem()[0]
                manufacturer = sys_info.Manufacturer.lower()
                
                if "dell" in manufacturer:
                    brand = "Dell"
                elif "lenovo" in manufacturer:
                    brand = "Lenovo"
                elif "hp" in manufacturer or "hewlett-packard" in manufacturer:
                    brand = "HP"
                elif "asus" in manufacturer:
                    brand = "ASUS"
                elif "acer" in manufacturer:
                    brand = "Acer"
                elif "apple" in manufacturer:
                    brand = "Apple"
                elif "msi" in manufacturer or "micro-star" in manufacturer:
                    brand = "MSI"
                else:
                    brand = sys_info.Manufacturer.strip()
            except Exception:
                pass
        return brand

    def get_location(self) -> dict:
        """Fetches approximate GPS coordinates via IP-API."""
        try:
            # IP-API is free for non-commercial use, requires no API key.
            response = requests.get("http://ip-api.com/json/", timeout=5)
            if response.status_code == 200:
                data = response.json()
                if data.get("status") == "success":
                    self.location = {
                        "lat": data.get("lat"),
                        "lon": data.get("lon"),
                        "city": data.get("city"),
                        "region": data.get("regionName"),
                        "country": data.get("country")
                    }
                    return self.location
        except requests.RequestException:
            pass
        return None

    def generate_service_center_link(self) -> str:
        """Generates a Google Maps link for the service center."""
        if not self.location:
            self.get_location()

        search_query = f"official {self.brand} service center"
        
        if self.location and self.location.get("city"):
            # If we have location, we append the city to ensure highly relevant local results.
            search_query += f" near {self.location['city']}, {self.location['region']}"
        else:
            # Fallback handling: generic 'near me'
            search_query += " near me"

        encoded_query = urllib.parse.quote(search_query)
        self.google_maps_url = f"https://www.google.com/maps/search/?api=1&query={encoded_query}"
        
        return self.google_maps_url

    def get_support_info(self) -> dict:
        """Returns a compiled dictionary of support information."""
        self.generate_service_center_link()
        
        return {
            "brand": self.brand,
            "location_status": "Located via IP GPS" if self.location else "Location fallback (IP-API Failed)",
            "city": self.location["city"] if self.location else "Unknown",
            "maps_url": self.google_maps_url
        }
