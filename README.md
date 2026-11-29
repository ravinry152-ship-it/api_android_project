# farmer_degital_api


$env:NGROK_AUTHTOKEN="3MGJ9KlLc1TOsO5aPLqroXB5Loc_42pKxeSGVdRaKKTA318cW"

docker run --rm -it `
  -e NGROK_AUTHTOKEN `
  ngrok/ngrok:latest `
  http host.docker.internal:8000