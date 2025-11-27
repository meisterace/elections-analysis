import os

from flask import request, send_file, after_this_request
from core.div_two import DivTwo
from core.exceptions import MissingParameterValue


async def process_agent_allocation_form_request():
    country = request.args.get('country')
    div_two = request.args.get('div_two')

    if country is None:
        raise MissingParameterValue('country')

    if div_two is None:
        raise MissingParameterValue('div_two')

    div_two_obj = DivTwo(country_name=country, div_two_name=div_two)
    form_path = div_two_obj.get_agent_allocation_form()

    @after_this_request
    def remove_file(response):
        try:
            os.remove(form_path)
        except Exception as e:
            pass

        return response

    return send_file(form_path, as_attachment=True)
