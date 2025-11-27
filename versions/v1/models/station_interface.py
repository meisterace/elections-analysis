from sqlalchemy import Column, Integer, String, Float
from database.base import Base


class StationInterface(Base):
    __abstract__ = True

    id = Column(Integer, primary_key=True)
    name = Column(String(200))
    country = Column(String(100))
    div_one = Column(String(100))
    div_two = Column(String(100))
    div_three = Column(String(120))
    latitude = Column(Float)
    longitude = Column(Float)
    altitude = Column(Float)
    image_name = Column(String(120))
    image_url = Column(String(120))
    maps_link = Column(String(255))
    bearing = Column(Float)
    azimuth = Column(Float)

    def set_maps_link(self):
        if self.latitude is not None and self.longitude is not None:
            self.maps_link = f'https://www.google.com/maps?q={self.latitude},{self.longitude}'
        else:
            self.maps_link = None

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "div_one": self.div_one,
            "div_two": self.div_two,
            "div_three": self.div_three,
            "country": self.country,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "altitude": self.altitude,
            "image_name": self.image_name,
            "image_url": self.image_url,
            "maps_link": self.maps_link,
            "bearing": self.bearing,
            "azimuth": self.azimuth
        }
