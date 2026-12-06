<?php

declare(strict_types=1);

namespace App\Api;

use ApiPlatform\Metadata\ApiResource;
use ApiPlatform\Metadata\Get;
use ApiPlatform\OpenApi\Model\Operation;
use ApiPlatform\OpenApi\Model\Parameter;
use App\Dispatch\QueueProvider;

#[ApiResource(operations: [
    new Get(
        uriTemplate: '/interventions',
        openapi: new Operation(
            summary: 'Consulter la file des interventions',
            parameters: [
                new Parameter(name: 'mode', in: 'query', schema: ['type' => 'string', 'enum' => ['legacy', 'legacy-plus', 'targeted'], 'default' => 'legacy']),
                new Parameter(name: 'profile', in: 'query', schema: ['type' => 'string', 'enum' => ['standard', 'qa'], 'default' => 'standard']),
            ],
        ),
        provider: QueueProvider::class,
    ),
])]
final readonly class QueueSnapshot
{
    /**
     * @param list<array<string, string|null>> $interventions
     */
    public function __construct(
        public string $mode,
        public string $profile,
        public string $strategy,
        public string $decision,
        public array $interventions,
    ) {
    }
}
