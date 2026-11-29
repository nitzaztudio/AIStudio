"""sRGB matrix shared with the browser preview; offsets use normalized RGB."""
from app.services.editor_models import ColorGrade


def color_matrix(color: ColorGrade):
    contrast, saturation = color.contrast/100, color.saturation/100
    gains = (1+color.temperature*.0015, 1, 1-color.temperature*.0015)
    weights = (.2126, .7152, .0722)
    offset = (1-contrast)/2 + color.brightness/200
    return [[gains[i]*contrast*((saturation if i==j else 0)+(1-saturation)*weights[j])
             for j in range(3)] + [gains[i]*offset] for i in range(3)]


def color_filters(color: ColorGrade):
    if color == ColorGrade():
        return []
    rows = color_matrix(color)
    channels = ('r','g','b')
    expressions = []
    for name, row in zip(channels,rows):
        terms = [f'{coefficient:.10g}*{channel}(X,Y)' for coefficient,channel in zip(row[:3],channels)]
        expression = '+'.join(terms)+f'+({row[3]*255:.10g})'
        expressions.append(f"{name}='clip({expression},0,255)'")
    return ['format=gbrp','geq='+':'.join(expressions)]
