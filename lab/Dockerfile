FROM python:3.12-alpine

WORKDIR /lab
COPY requirements-dev.txt /lab/requirements-dev.txt
# tests/test_scripts.py shells out to `bash -n`; alpine ships without bash.
RUN apk add --no-cache bash && pip install --no-cache-dir -r requirements-dev.txt

COPY tests /lab/tests
COPY course /lab/course
COPY attacker-tools /lab/attacker-tools
COPY solutions /lab/solutions
COPY docker-compose.yml /lab/docker-compose.yml
COPY docker-compose.hardened.yml /lab/docker-compose.hardened.yml
COPY pytest.ini /lab/pytest.ini
COPY COURSE_SUMMARY.md /lab/COURSE_SUMMARY.md
COPY lab/www /lab/lab/www
COPY lab/validate.sh /lab/lab/validate.sh

CMD ["python", "-m", "pytest"]
