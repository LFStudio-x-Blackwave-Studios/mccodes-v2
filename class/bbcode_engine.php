<?php
declare(strict_types=1);

/**
 * MCCodes Version 2.0.5b
 * Copyright (C) 2005-2012 Dabomstew
 * All rights reserved.
 *
 * Redistribution of this code in any form is prohibited, except in
 * the specific cases set out in the MCCodes Customer License.
 *
 * This code license may be used to run one (1) game.
 * A game is defined as the set of users and other game database data,
 * so you are permitted to create alternative clients for your game.
 *
 * If you did not obtain this code from MCCodes.com, you are in all likelihood
 * using it illegally. Please contact MCCodes to discuss licensing options
 * in this case.
 *
 * File: bbcode_engine.php
 * Signature: d34c12616ac9beca032b0eb80ba92a98
 * Date: Fri, 20 Apr 12 08:50:30 +0000
 * @noinspection SpellCheckingInspection
 */

class bbcode_engine
{
    /**
     * Capture for an option ([tag=option]) or for a body that ends up inside an
     * attribute. The post text is HTML-escaped before parsing, so a quote or an
     * angle bracket here can only come from markup an earlier tag generated.
     * Refusing them stops a capture from spanning that markup and unbalancing
     * its quotes (A3).
     */
    public const OPTION = "([^\\]<>']+?)";
    public const ATTR_BODY = "([^\\[\\]<>']+?)";
    private static ?self $instance = null;
    public array $parsings = [];
    public array $htmls = [];
    public array $parsings_with_callbacks = [];
    public array $htmls_with_callbacks = [];
    public static function getInstance(): ?self
    {
        if (self::$instance === null) {
            self::$instance = new self();
        }
        return self::$instance;
    }

    /**
     * @param string $tag
     * @return void
     */
    public function simple_bbcode_tag(string $tag = ''): void
    {
        if (!$tag) {
            return;
        }
        $this->parsings[] = '/\[' . $tag . '\](.+?)\[\/' . $tag . '\]/';
        $this->htmls[]    = '<' . $tag . ">\\1</" . $tag . '>';
    }

    /**
     * @param string $tag
     * @param string $reptag
     * @return void
     */
    public function adv_bbcode_tag(string $tag = '', string $reptag = ''): void
    {
        if (!$tag) {
            return;
        }
        $this->parsings[] = '/\[' . $tag . '\](.+?)\[\/' . $tag . '\]/';
        $this->htmls[]    = '<' . $reptag . ">\\1</" . $reptag . '>';
    }

    /**
     * @param string $tag
     * @param string $optionval
     * @return void
     */
    public function simple_option_tag(string $tag = '', string $optionval = ''): void
    {
        if ($tag == '' || $optionval == '') {
            return;
        }
        $this->parsings[] =
            '/\[' . $tag . '=' . self::OPTION . '\](.+?)\[\/' . $tag . '\]/';
        $this->htmls[]    =
            '<' . $tag . ' ' . $optionval . "='\\1'>\\2</" . $tag . '>';
    }

    /**
     * @param string $tag
     * @param string $reptag
     * @param string $optionval
     * @return void
     */
    public function adv_option_tag(string $tag = '', string $reptag = '', string $optionval = ''): void
    {

        if ($tag == '' || $optionval == '' || $reptag == '') {
            return;
        }
        $this->parsings[] =
            '/\[' . $tag . '=' . self::OPTION . '\](.+?)\[\/' . $tag . '\]/';
        $this->htmls[]    =
            '<' . $reptag . ' ' . $optionval . "='\\1'>\\2</" . $reptag
            . '>';
    }

    /**
     * @param string $tag
     * @param string $reptag
     * @param string $optionval
     * @return void
     */
    public function adv_option_tag_em(string $tag = '', string $reptag = '', string $optionval = ''): void
    {

        if ($tag == '' || $optionval == '' || $reptag == '') {
            return;
        }
        $this->parsings[] =
            '/\[' . $tag . '=' . self::OPTION . '\](.+?)\[\/' . $tag . '\]/';
        $this->htmls[]    =
            '<' . $reptag . ' ' . $optionval . "='mailto:\\1'>\\2</"
            . $reptag . '>';
    }

    /**
     * @param string $tag
     * @param string $optionval
     * @return void
     */
    public function simp_option_notext(string $tag = '', string $optionval = ''): void
    {

        if ($tag == '' || $optionval == '') {
            return;
        }
        $this->parsings[] = '/\[' . $tag . '=' . self::OPTION . '\]/';
        $this->htmls[]    = '<' . $tag . ' ' . $optionval . "='\\1' />";
    }

    /**
     * @param string $tag
     * @param string $reptag
     * @param string $optionval
     * @return void
     */
    public function adv_option_notext(string $tag = '', string $reptag = '', string $optionval = ''): void
    {

        if ($tag == '' || $optionval == '' || $reptag == '') {
            return;
        }
        $this->parsings[] = '/\[' . $tag . '=' . self::OPTION . '\]/';
        $this->htmls[]    = '<' . $reptag . ' ' . $optionval . "='\\1' />";
    }

    /**
     * @param string $tag
     * @param string $reptag
     * @param string $optionval
     * @return void
     */
    public function adv_option_notext_em(string $tag = '', string $reptag = '', string $optionval = ''): void
    {

        if ($tag == '' || $optionval == '' || $reptag == '') {
            return;
        }
        $this->parsings[] = '/\[' . $tag . '=' . self::OPTION . '\]/';
        $this->htmls[]    =
            '<' . $reptag . ' ' . $optionval . "='mailto:\\1' >\\1</"
            . $reptag . '>';
    }

    /**
     * @param string $tag
     * @param string $optionval
     * @return void
     */
    public function simp_bbcode_att(string $tag = '', string $optionval = ''): void
    {

        if ($tag == '' || $optionval == '') {
            return;
        }
        $this->parsings[] = '/\[' . $tag . '\]' . self::ATTR_BODY . '\[\/' . $tag . '\]/';
        $this->htmls[]    = '<' . $tag . ' ' . $optionval . "='\\1' />";
    }

    /**
     * @param string $tag
     * @param string $reptag
     * @param string $optionval
     * @return void
     */
    public function adv_bbcode_att(string $tag = '', string $reptag = '', string $optionval = ''): void
    {

        if ($tag == '' || $optionval == '' || $reptag == '') {
            return;
        }
        $this->parsings[] = '/\[' . $tag . '\]' . self::ATTR_BODY . '\[\/' . $tag . '\]/';
        $this->htmls[]    = '<' . $reptag . ' ' . $optionval . "='\\1' />";
    }

    /**
     * @param string $tag
     * @param string $reptag
     * @param string $optionval
     * @return void
     */
    public function adv_bbcode_att_em(string $tag = '', string $reptag = '', string $optionval = ''): void
    {

        if ($tag == '' || $optionval == '' || $reptag == '') {
            return;
        }
        $this->parsings[] = '/\[' . $tag . '\]' . self::ATTR_BODY . '\[\/' . $tag . '\]/';
        $this->htmls[]    =
            '<' . $reptag . ' ' . $optionval . "='mailto:\\1'>\\1</"
            . $reptag . '>';
    }

    /**
     * @param string $bbcode
     * @param string $html
     * @return void
     */
    public function cust_tag(string $bbcode = '', string $html = ''): void
    {

        if ($bbcode == '' || $html == '') {
            return;
        }
        $this->parsings[] = $bbcode;
        $this->htmls[]    = $html;
    }

    /**
     * @param string $bbcode
     * @param string $function_name
     * @return void
     */
    public function cust_tag_with_callback(string $bbcode = '', string $function_name = ''): void
    {

        if ($bbcode == '' || $function_name == '') {
            return;
        }
        $this->parsings_with_callbacks[] = $bbcode;
        $this->htmls_with_callbacks[]    = $function_name;
    }

    /**
     * @param $text
     * @return array|string|null
     */
    public function parse_bbcode($text): array|string|null
    {

        $i = 0;
        while (isset($this->parsings[$i])) {

            $text =
                preg_replace($this->parsings[$i], $this->htmls[$i], $text);
            $i++;
        }
        $j = 0;
        while (isset($this->parsings_with_callbacks[$j])) {
            $text = preg_replace_callback($this->parsings_with_callbacks[$j], $this->htmls_with_callbacks[$j], $text);
            ++$j;
        }
        return $text;
    }

    /**
     * Checks a link or image address from a post. The text was HTML-escaped
     * before parsing, so it is decoded first and checked as the browser will
     * see it: only absolute http(s) URLs pass.
     * @param string $raw
     * @return string|null The decoded URL, or null if it is refused
     */
    public static function safe_url(string $raw): ?string
    {
        $url = trim(html_entity_decode($raw, ENT_QUOTES | ENT_HTML5, 'UTF-8'));
        if (!preg_match('~^https?://[^\s\x00-\x1f\x7f<>"\'`\\\\]+$~i', $url))
        {
            return null;
        }
        $parts = parse_url($url);
        if (!is_array($parts) || empty($parts['host'])
                || !in_array(strtolower($parts['scheme'] ?? ''), ['http', 'https'], true))
        {
            return null;
        }
        return $url;
    }

    /**
     * Callback for [url=...]text[/url]: a link only for http(s) addresses,
     * otherwise the tag is left as written.
     * @param array $m
     * @return string
     */
    public static function url_tag(array $m): string
    {
        $url = self::safe_url($m[1]);
        if ($url === null)
        {
            // Leave the tag as written: dropping characters here could
            // unbalance markup an earlier tag generated (A3)
            return $m[0];
        }
        return "<a href='" . htmlspecialchars($url, ENT_QUOTES, 'UTF-8') . "'>" . $m[2] . '</a>';
    }

    /**
     * Callback for [style=...]text[/style]: keeps only text styling
     * (colours, weight, decoration, font), so a post can't position or
     * size itself over the page.
     * @param array $m
     * @return string
     */
    public static function style_tag(array $m): string
    {
        $allowed = ['color', 'background-color', 'font-weight', 'font-style',
                'text-decoration', 'font-family'];
        $css = html_entity_decode($m[1], ENT_QUOTES | ENT_HTML5, 'UTF-8');
        $keep = [];
        foreach (explode(';', $css) as $decl)
        {
            $kv = explode(':', $decl, 2);
            if (count($kv) !== 2)
            {
                continue;
            }
            $prop = strtolower(trim($kv[0]));
            $val = trim($kv[1]);
            if (in_array($prop, $allowed, true)
                    && preg_match('/^[#a-z0-9 .,%-]{1,60}$/i', $val))
            {
                $keep[] = $prop . ': ' . $val;
            }
        }
        if (!$keep)
        {
            return $m[0]; // as written, see url_tag()
        }
        return "<span style='" . htmlspecialchars(implode('; ', $keep), ENT_QUOTES, 'UTF-8') . "'>"
                . $m[2] . '</span>';
    }

    /**
     * @return array
     */
    public function export_parsings(): array
    {
        return $this->parsings;
    }

    /**
     * @return array
     */
    public function export_htmls(): array
    {
        return $this->htmls;
    }
}
