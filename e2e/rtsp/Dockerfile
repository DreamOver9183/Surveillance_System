# 測試用 RTSP 伺服器：cam1…cam15，1280x720、30 fps H.264。
# 外圍是會動的圖樣加雜訊（讓解碼成本接近真實畫面），中央是可辨識的底色。
FROM python:3.12-slim AS face
RUN pip download --no-cache-dir --no-deps -d /wheel ultralytics==8.3.39 \
    && python -m zipfile -e /wheel/*.whl /unpacked

FROM bluenviron/mediamtx:1.15.0-ffmpeg
RUN apk add --no-cache ttf-dejavu
COPY --from=face /unpacked/ultralytics/assets/zidane.jpg /media/face.jpg
COPY colors.txt /media/colors.txt
RUN set -eu; while read -r n color; do \
      box="drawbox=x=320:y=180:w=640:h=360:color=0x${color}:t=fill"; \
      label="drawtext=fontfile=/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf:text='CAM ${n}':fontsize=64:fontcolor=white:borderw=3:x=(w-tw)/2:y=210"; \
      scene="testsrc2=s=1280x720:r=30:d=10,noise=alls=10:allf=t,${box},${label}"; \
      if [ "$n" = 1 ]; then \
        ffmpeg -nostdin -loglevel error -f lavfi -i "$scene" -i /media/face.jpg \
          -filter_complex "[1:v]scale=480:270[f];[0:v][f]overlay=800:450" \
          -c:v libx264 -preset veryfast -b:v 3M -maxrate 4M -bufsize 6M -bf 0 -g 30 -pix_fmt yuv420p "/media/cam${n}.mp4"; \
      else \
        ffmpeg -nostdin -loglevel error -f lavfi -i "$scene" \
          -c:v libx264 -preset veryfast -b:v 3M -maxrate 4M -bufsize 6M -bf 0 -g 30 -pix_fmt yuv420p "/media/cam${n}.mp4"; \
      fi; \
    done < /media/colors.txt
COPY mediamtx.yml /mediamtx.yml
