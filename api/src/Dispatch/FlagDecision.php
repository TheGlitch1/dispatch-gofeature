<?php

declare(strict_types=1);

namespace App\Dispatch;

use GuzzleHttp\Client;
use OpenFeature\OpenFeatureAPI;
use OpenFeature\Providers\GoFeatureFlag\config\Config;
use OpenFeature\Providers\GoFeatureFlag\GoFeatureFlagProvider;
use OpenFeature\implementation\flags\MutableEvaluationContext;
use Symfony\Component\Yaml\Exception\ParseException;
use Symfony\Component\Yaml\Yaml;

final readonly class FlagDecision
{
    private const FLAG = 'smart_dispatch';

    public function __construct(
        private bool $compiledFlag,
        private string $legacyFile,
        private string $goffEndpoint,
    ) {
    }

    /** @return array{enabled: bool, reason: string} */
    public function resolve(string $mode, string $profile): array
    {
        // Legacy: value compiled into the container at build time; changing it needs a rebuild.
        if ($mode === 'legacy') {
            return ['enabled' => $this->compiledFlag, 'reason' => 'config'];
        }

        // Legacy ++: same global boolean, but the mounted file is re-read on every request.
        if ($mode === 'legacy-plus') {
            try {
                $flags = is_readable($this->legacyFile) ? Yaml::parseFile($this->legacyFile) : null;
                $value = is_array($flags) ? ($flags[self::FLAG] ?? null) : null;
            } catch (ParseException) {
                $value = null;
            }

            return is_bool($value)
                ? ['enabled' => $value, 'reason' => 'yaml']
                : ['enabled' => false, 'reason' => 'fallback'];
        }

        $config = new Config(
            endpoint: $this->goffEndpoint,
            httpclient: new Client(['timeout' => 1.5, 'connect_timeout' => 0.5]),
        );

        $api = OpenFeatureAPI::getInstance();
        $api->setProvider(new GoFeatureFlagProvider($config));
        $context = new MutableEvaluationContext('dispatch-'.$profile);
        $details = $api->getClient()->getBooleanDetails(self::FLAG, false, $context);

        return $details->getError() !== null
            ? ['enabled' => false, 'reason' => 'fallback']
            : ['enabled' => $details->getValue() === true, 'reason' => 'goff'];
    }
}
