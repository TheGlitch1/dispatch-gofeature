<?php

declare(strict_types=1);

namespace App\Dispatch;

use ApiPlatform\Metadata\Operation;
use ApiPlatform\State\ProviderInterface;
use App\Api\QueueSnapshot;
use Symfony\Component\HttpFoundation\RequestStack;
use Symfony\Component\HttpKernel\Exception\BadRequestHttpException;

/** @implements ProviderInterface<QueueSnapshot> */
final readonly class QueueProvider implements ProviderInterface
{
    private const CRITICALITY = ['critique' => 0, 'haute' => 1, 'standard' => 2];

    public function __construct(
        private RequestStack $requests,
        private FlagDecision $flags,
        private string $fixtureFile,
    ) {
    }

    public function provide(Operation $operation, array $uriVariables = [], array $context = []): QueueSnapshot
    {
        $query = $this->requests->getCurrentRequest()?->query;
        $mode = $query?->getString('mode', 'legacy') ?? 'legacy';
        $profile = $query?->getString('profile', 'standard') ?? 'standard';

        if (!in_array($mode, ['legacy', 'targeted'], true) || !in_array($profile, ['standard', 'qa'], true)) {
            throw new BadRequestHttpException('Mode ou profil de démonstration invalide.');
        }

        $decision = $this->flags->resolve($mode, $profile);
        $rows = json_decode(file_get_contents($this->fixtureFile), true, flags: JSON_THROW_ON_ERROR);

        // This is the deliberately flawed candidate rule for the EIP scenario.
        // The missing deadline check wrongly wins over criticality.
        usort($rows, $decision['enabled'] ? self::compareCandidate(...) : self::compareArrival(...));

        foreach ($rows as &$row) {
            $row['reason'] = match (true) {
                !$decision['enabled'] => 'Ordre d’arrivée',
                $row['deadline'] === null => 'Échéance absente',
                default => 'Criticité, puis échéance',
            };
        }
        unset($row);

        return new QueueSnapshot(
            $mode,
            $profile,
            $decision['enabled'] ? 'priority' : 'arrival',
            $decision['reason'],
            $rows,
        );
    }

    private static function compareArrival(array $left, array $right): int
    {
        return [$left['receivedAt'], $left['id']] <=> [$right['receivedAt'], $right['id']];
    }

    private static function compareCandidate(array $left, array $right): int
    {
        return [
            $left['deadline'] === null, self::CRITICALITY[$left['criticality']], $left['deadline'], $left['receivedAt'], $left['id'],
        ] <=> [
            $right['deadline'] === null, self::CRITICALITY[$right['criticality']], $right['deadline'], $right['receivedAt'], $right['id'],
        ];
    }
}
