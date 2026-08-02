FROM python:3.12

# environment variables
ENV PYTHONDONTWRITEBYTECODE 1
ENV PYTHONUNBUFFERED 1
ENV app_port 8000

RUN pip install --upgrade pip

WORKDIR /code

COPY ./requirements.txt .
RUN pip install -r requirements.txt

COPY ./ /code

EXPOSE ${app_port}

# Production default: gunicorn serving the Django WSGI app
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--timeout", "120"]
