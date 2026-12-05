FROM composer:2 AS composer_bin
FROM php:8.3-cli-alpine
RUN apk add --no-cache unzip
COPY --from=composer_bin /usr/bin/composer /usr/local/bin/composer
WORKDIR /app
COPY composer.* ./
RUN composer install --no-dev --no-interaction --prefer-dist --no-progress
COPY config ./config
COPY public ./public
COPY src ./src
COPY data ./data
COPY bin ./bin
RUN APP_ENV=prod GOFF_ENDPOINT=http://flags:1031 php bin/console assets:install public
CMD ["php", "-S", "0.0.0.0:8080", "-t", "public"]
