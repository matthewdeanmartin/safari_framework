# An emulated Atari that answers questions about BASIC. See ops/basic.md.
# atari800 is GPL; it is built here and used as a program, and nothing of it is shipped.
FROM debian:trixie
RUN apt-get update -qq && apt-get install -y -qq git build-essential autoconf automake \
    libpng-dev zlib1g-dev python3 ca-certificates
RUN git clone -q --depth 1 https://github.com/atari800/atari800 /opt/atari800
WORKDIR /opt/atari800
RUN ./autogen.sh && ./configure --target=libatari800 --disable-netsio && make -j8 CFLAGS="-O2 -w"
COPY judge.c ask.py /opt/
RUN gcc -w -O1 -Isrc/libatari800 -Isrc /opt/judge.c src/libatari800.a -lm -lz -lpng -lpthread \
    -o /usr/local/bin/judge
WORKDIR /questions
ENTRYPOINT ["python3", "/opt/ask.py"]
