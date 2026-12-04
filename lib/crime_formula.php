<?php
declare(strict_types=1);
/**
 * Crime success formulas (crimes.crimePERCFORM), worked out without eval().
 *
 * A formula may only hold numbers, + - * / ( ), spaces and the names LEVEL, CRIMEXP, EXP, WILL and IQ,
 * which stand for the player's own values, for example ((WILL*0.8)/2.5)+(LEVEL/4).
 * staff_crimes.php refuses anything else when a crime is saved. docrime.php treats a stored formula
 * that still doesn't parse (one saved before this check) as 0% and logs it, so a formula is never run as code.
 */

const CRIME_FORMULA_NAMES = ['LEVEL', 'CRIMEXP', 'EXP', 'WILL', 'IQ'];
const CRIME_FORMULA_MAX_LENGTH = 1000;
const CRIME_FORMULA_MAX_DEPTH = 50;

/**
 * Split a formula into numbers, operators, brackets and names.
 * @param string $formula
 * @return array|null null if anything else is in it
 */
function crime_formula_tokens(string $formula): ?array
{
    if (strlen($formula) > CRIME_FORMULA_MAX_LENGTH) {
        return null;
    }
    $tokens = [];
    $len    = strlen($formula);
    $i      = 0;
    while ($i < $len) {
        $ch = $formula[$i];
        if ($ch === ' ' || $ch === "\t" || $ch === "\r" || $ch === "\n") {
            $i++;
        } elseif (str_contains('+-*/()', $ch)) {
            $tokens[] = $ch;
            $i++;
        } elseif (preg_match('/\G(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)/', $formula, $m, 0, $i)) {
            $tokens[] = (float)$m[0];
            $i       += strlen($m[0]);
        } elseif (preg_match('/\G[A-Za-z_]+/', $formula, $m, 0, $i)) {
            if (!in_array($m[0], CRIME_FORMULA_NAMES, true)) {
                return null;
            }
            $tokens[] = ['name' => $m[0]];
            $i       += strlen($m[0]);
        } else {
            return null;
        }
    }
    return $tokens ?: null;
}

/**
 * Parse a formula into a small tree: a number, ['name' => NAME], ['op' => '+', 'l' => .., 'r' => ..]
 * or ['neg' => ..]. Usual precedence: brackets, then unary + and -, then * and /, then + and -.
 * @param string $formula
 * @return array|float|null null if it is not a plain arithmetic formula
 */
function crime_formula_parse(string $formula): array|float|null
{
    $tokens = crime_formula_tokens($formula);
    if ($tokens === null) {
        return null;
    }
    $pos  = 0;
    $tree = _crime_formula_sum($tokens, $pos, 0);
    return ($tree !== null && $pos === count($tokens)) ? $tree : null;
}

/** @internal */
function _crime_formula_sum(array $t, int &$pos, int $depth): array|float|null
{
    $left = _crime_formula_product($t, $pos, $depth);
    while ($left !== null && isset($t[$pos]) && ($t[$pos] === '+' || $t[$pos] === '-')) {
        $op    = $t[$pos++];
        $right = _crime_formula_product($t, $pos, $depth);
        $left  = $right === null ? null : ['op' => $op, 'l' => $left, 'r' => $right];
    }
    return $left;
}

/** @internal */
function _crime_formula_product(array $t, int &$pos, int $depth): array|float|null
{
    $left = _crime_formula_unary($t, $pos, $depth);
    while ($left !== null && isset($t[$pos]) && ($t[$pos] === '*' || $t[$pos] === '/')) {
        $op    = $t[$pos++];
        $right = _crime_formula_unary($t, $pos, $depth);
        $left  = $right === null ? null : ['op' => $op, 'l' => $left, 'r' => $right];
    }
    return $left;
}

/** @internal */
function _crime_formula_unary(array $t, int &$pos, int $depth): array|float|null
{
    if ($depth > CRIME_FORMULA_MAX_DEPTH || !isset($t[$pos])) {
        return null;
    }
    $tok = $t[$pos];
    if ($tok === '+' || $tok === '-') {
        $pos++;
        $inner = _crime_formula_unary($t, $pos, $depth + 1);
        if ($inner === null) {
            return null;
        }
        return $tok === '-' ? ['neg' => $inner] : $inner;
    }
    if ($tok === '(') {
        $pos++;
        $inner = _crime_formula_sum($t, $pos, $depth + 1);
        if ($inner === null || ($t[$pos] ?? null) !== ')') {
            return null;
        }
        $pos++;
        return $inner;
    }
    if (is_float($tok) || is_array($tok)) {
        $pos++;
        return $tok;
    }
    return null;
}

/**
 * Work out a parsed formula with the given values for the names.
 * @param array|float $node
 * @param array $values NAME => number
 * @return float|null null on division by zero or a result that isn't a finite number
 */
function crime_formula_evaluate(array|float $node, array $values): ?float
{
    if (is_float($node)) {
        return $node;
    }
    if (isset($node['name'])) {
        return (float)($values[$node['name']] ?? 0);
    }
    if (isset($node['neg'])) {
        $v = crime_formula_evaluate($node['neg'], $values);
        return $v === null ? null : -$v;
    }
    $l = crime_formula_evaluate($node['l'], $values);
    $r = crime_formula_evaluate($node['r'], $values);
    if ($l === null || $r === null) {
        return null;
    }
    $v = match ($node['op']) {
        '+' => $l + $r,
        '-' => $l - $r,
        '*' => $l * $r,
        '/' => $r == 0.0 ? null : $l / $r,
    };
    return ($v === null || !is_finite($v)) ? null : $v;
}

/**
 * Whether staff may save this formula: plain arithmetic with the five names only.
 * @param string $formula
 * @return bool
 */
function crime_formula_is_valid(string $formula): bool
{
    return crime_formula_parse($formula) !== null;
}

/**
 * The success chance (in %) a formula gives this player.
 * @param string $formula
 * @param array $player a users + userstats row ($ir)
 * @return float|null null if the formula is not plain arithmetic, or can't be worked out (division by zero)
 */
function crime_formula_rate(string $formula, array $player): ?float
{
    $tree = crime_formula_parse($formula);
    if ($tree === null) {
        return null;
    }
    return crime_formula_evaluate($tree, [
        'LEVEL' => $player['level'] ?? 0,
        'CRIMEXP' => $player['crimexp'] ?? 0,
        'EXP' => $player['exp'] ?? 0,
        'WILL' => $player['will'] ?? 0,
        'IQ' => $player['IQ'] ?? 0,
    ]);
}
