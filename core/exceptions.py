class InvalidParameterValue(Exception):
    def __init__(self, parameter_name=None, parameter_value=None, message=None):
        if message is None:
            message = f"Invalid value for parameter '{parameter_name}': '{parameter_value}'"

        super().__init__(message)
        self.parameter_name = parameter_name
        self.parameter_value = parameter_value


class MissingParameterValue(Exception):
    def __init__(self, parameter_name=None, message=None):
        if message is None:
            message = f"Missing value for parameter: '{parameter_name}'"

        super().__init__(message)
        self.parameter_name = parameter_name


class DataMissMatchError(Exception):
    def __init__(self, message):
        message = f"Data mismatch error: {message}"
        super().__init__(message)
