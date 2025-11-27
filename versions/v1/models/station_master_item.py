from sqlalchemy import Column, String
from sqlalchemy.orm import relationship
from versions.v1.models.station_interface import StationInterface
from versions.v1.models.station_log_item import StationLogItem


class StationMasterItem(StationInterface):
    __tablename__ = 'station_master_items'

    code = Column(String(120), nullable=False, unique=True)
    accuracy = Column(String(120))
    selection_scheme = Column(String(120))

    logs = relationship(
        'StationLogItem',
        backref='station_master_items',
        lazy='joined',
        order_by=StationLogItem.time_submitted.desc()
    )

    def to_dict(self):
        _dict = super().to_dict()
        _dict['code'] = self.code
        _dict['accuracy'] = self.accuracy
        _dict['selection_scheme'] = self.selection_scheme
        _dict['logs'] = []
        for log in self.logs:
            _dict['logs'].append(log.to_dict())

        return _dict
