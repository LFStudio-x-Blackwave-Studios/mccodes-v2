<?php
declare(strict_types=1);
/**
 * MCCodes v2 by Dabomstew & ColdBlooded
 *
 * Repository: https://github.com/davemacaulay/mccodesv2
 * License: MIT License
 */

/**
 * Return the difference between the current time and a given time, formatted in appropriate units so the number is not too big or small.
 * @param string|int $time_stamp The timestamp to find the difference to.
 * @return string The difference formatted in units so that the numerical component is not less than 1 or absurdly large.
 */
function datetime_parse(string|int $time_stamp): string
{
    $time_difference = ($_SERVER['REQUEST_TIME'] - (int)$time_stamp);
    $unit =
            ['second', 'minute', 'hour', 'day', 'week', 'month', 'year'];
    $lengths = [60, 60, 24, 7, 4.35, 12];
    for ($i = 0; $time_difference >= $lengths[$i]; $i++)
    {
        $time_difference = $time_difference / $lengths[$i];
    }
    $time_difference = round($time_difference);
    return $time_difference . ' ' . $unit[$i]
            . (($time_difference > 1 OR $time_difference < 1) ? 's'
                    : '') . ' ago';
}

/**
 * Format money in the way humans expect to read it.
 * @param int|float|string $muny The amount of money to display
 * @param string $symb The money unit symbol to use, e.g. $
 * @return string
 */
function money_formatter(int|float|string $muny, string $symb = '$'): string
{
    return $symb . number_format((float)$muny);
}

/**
 * Constructs a drop-down listbox of all the item types in the game to let the user select one.
 * @param string $ddname The "name" attribute the &lt;select&gt; attribute should have
 * @param int $selected [optional] The <i>ID number</i> of the item type which should be selected by default.<br />
 * Not specifying this or setting it to -1 makes the first item type alphabetically be selected.
 * @return string The HTML code for the listbox, to be inserted in a form.
 */
function itemtype_dropdown(string $ddname = 'item_type', int|string|null $selected = -1): string
{
    // Callers pass ids straight from DB rows or forms, which are strings
    $selected = (int)($selected ?? -1);
    global $db;
    $ret = "<select name='$ddname' type='dropdown'>";
    $q =
            $db->query(
                'SELECT `itmtypeid`, `itmtypename`
    				 FROM `itemtypes`
    				 ORDER BY `itmtypename` ASC');
    if ($selected == -1)
    {
        $first = 0;
    }
    else
    {
        $first = 1;
    }
    while ($r = $db->fetch_row($q))
    {
        $ret .= "\n<option value='{$r['itmtypeid']}'";
        if ($selected == $r['itmtypeid'] || $first == 0)
        {
            $ret .= " selected='selected'";
            $first = 1;
        }
        $ret .= ">{$r['itmtypename']}</option>";
    }
    $db->free_result($q);
    $ret .= "\n</select>";
    return $ret;
}

/**
 * Constructs a drop-down listbox of all the items in the game to let the user select one.
 * @param string $ddname The "name" attribute the &lt;select&gt; attribute should have
 * @param int $selected [optional] The <i>ID number</i> of the item which should be selected by default.<br />
 * Not specifying this or setting it to -1 makes the first item alphabetically be selected.
 * @return string The HTML code for the listbox, to be inserted in a form.
 */
function item_dropdown(string $ddname = 'item', int|string|null $selected = -1): string
{
    // Callers pass ids straight from DB rows or forms, which are strings
    $selected = (int)($selected ?? -1);
    global $db;
    $ret = "<select name='$ddname' type='dropdown'>";
    $q =
            $db->query(
                'SELECT `itmid`, `itmname`
    				 FROM `items`
    				 ORDER BY `itmname` ASC');
    if ($selected == -1)
    {
        $first = 0;
    }
    else
    {
        $first = 1;
    }
    while ($r = $db->fetch_row($q))
    {
        $ret .= "\n<option value='{$r['itmid']}'";
        if ($selected == $r['itmid'] || $first == 0)
        {
            $ret .= " selected='selected'";
            $first = 1;
        }
        $ret .= ">{$r['itmname']}</option>";
    }
    $db->free_result($q);
    $ret .= "\n</select>";
    return $ret;
}

/**
 * Constructs a drop-down listbox of all the items in the game to let the user select one, including a "None" option.
 * @param string $ddname The "name" attribute the &lt;select&gt; attribute should have
 * @param int $selected [optional] The <i>ID number</i> of the item which should be selected by default.<br />
 * Not specifying this or setting it to a number less than 1 makes "None" selected.
 * @return string The HTML code for the listbox, to be inserted in a form.
 */
function item2_dropdown(string $ddname = 'item', int|string|null $selected = -1): string
{
    // Callers pass ids straight from DB rows or forms, which are strings
    $selected = (int)($selected ?? -1);
    global $db;
    $ret = "<select name='$ddname' type='dropdown'>";
    $q =
            $db->query(
                'SELECT `itmid`, `itmname`
    				 FROM `items`
    				 ORDER BY `itmname` ASC');
    if ($selected < 1)
    {
        $ret .= "<option value='0' selected='selected'>-- None --</option>";
    }
    else
    {
        $ret .= "<option value='0'>-- None --</option>";
    }
    while ($r = $db->fetch_row($q))
    {
        $ret .= "\n<option value='{$r['itmid']}'";
        if ($selected == $r['itmid'])
        {
            $ret .= " selected='selected'";
        }
        $ret .= ">{$r['itmname']}</option>";
    }
    $db->free_result($q);
    $ret .= "\n</select>";
    return $ret;
}

/**
 * Constructs a drop-down listbox of all the locations in the game to let the user select one.
 * @param string $ddname The "name" attribute the &lt;select&gt; attribute should have
 * @param int $selected [optional] The <i>ID number</i> of the location which should be selected by default.<br />
 * Not specifying this or setting it to -1 makes the first item alphabetically be selected.
 * @return string The HTML code for the listbox, to be inserted in a form.
 */
function location_dropdown(string $ddname = 'location', int|string|null $selected = -1): string
{
    // Callers pass ids straight from DB rows or forms, which are strings
    $selected = (int)($selected ?? -1);
    global $db;
    $ret = "<select name='$ddname' type='dropdown'>";
    $q =
            $db->query(
                'SELECT `cityid`, `cityname`
    				 FROM `cities`
    				 ORDER BY `cityname` ASC');
    if ($selected == -1)
    {
        $first = 0;
    }
    else
    {
        $first = 1;
    }
    while ($r = $db->fetch_row($q))
    {
        $ret .= "\n<option value='{$r['cityid']}'";
        if ($selected == $r['cityid'] || $first == 0)
        {
            $ret .= " selected='selected'";
            $first = 1;
        }
        $ret .= ">{$r['cityname']}</option>";
    }
    $db->free_result($q);
    $ret .= "\n</select>";
    return $ret;
}

/**
 * Constructs a drop-down listbox of all the shops in the game to let the user select one.
 * @param string $ddname The "name" attribute the &lt;select&gt; attribute should have
 * @param int $selected [optional] The <i>ID number</i> of the shop which should be selected by default.<br />
 * Not specifying this or setting it to -1 makes the first shop alphabetically be selected.
 * @return string The HTML code for the listbox, to be inserted in a form.
 */
function shop_dropdown(string $ddname = 'shop', int|string|null $selected = -1): string
{
    // Callers pass ids straight from DB rows or forms, which are strings
    $selected = (int)($selected ?? -1);
    global $db;
    $ret = "<select name='$ddname' type='dropdown'>";
    $q =
            $db->query(
                'SELECT `shopID`, `shopNAME`
    				 FROM `shops`
    				 ORDER BY `shopNAME` ASC');
    if ($selected == -1)
    {
        $first = 0;
    }
    else
    {
        $first = 1;
    }
    while ($r = $db->fetch_row($q))
    {
        $ret .= "\n<option value='{$r['shopID']}'";
        if ($selected == $r['shopID'] || $first == 0)
        {
            $ret .= " selected='selected'";
            $first = 1;
        }
        $ret .= ">{$r['shopNAME']}</option>";
    }
    $db->free_result($q);
    $ret .= "\n</select>";
    return $ret;
}

/**
 * Constructs a drop-down listbox of all the registered users in the game to let the user select one.
 * @param string $ddname The "name" attribute the &lt;select&gt; attribute should have
 * @param int $selected [optional] The <i>ID number</i> of the user who should be selected by default.<br />
 * Not specifying this or setting it to -1 makes the first user alphabetically be selected.
 * @return string The HTML code for the listbox, to be inserted in a form.
 */
function user_dropdown(string $ddname = 'user', int|string|null $selected = -1): string
{
    // Callers pass ids straight from DB rows or forms, which are strings
    $selected = (int)($selected ?? -1);
    global $db;
    $ret = "<select name='$ddname' type='dropdown'>";
    $q =
            $db->query(
                'SELECT `userid`, `username`
    				 FROM `users`
    				 ORDER BY `username` ASC');
    if ($selected == -1)
    {
        $first = 0;
    }
    else
    {
        $first = 1;
    }
    while ($r = $db->fetch_row($q))
    {
        $ret .= "\n<option value='{$r['userid']}'";
        if ($selected == $r['userid'] || $first == 0)
        {
            $ret .= " selected='selected'";
            $first = 1;
        }
        $ret .= ">{$r['username']}</option>";
    }
    $db->free_result($q);
    $ret .= "\n</select>";
    return $ret;
}

/**
 * Constructs a drop-down listbox of all the challenge bot NPC users in the game to let the user select one.
 * @param string $ddname The "name" attribute the &lt;select&gt; attribute should have
 * @param int $selected [optional] The <i>ID number</i> of the bot who should be selected by default.<br />
 * Not specifying this or setting it to -1 makes the first bot alphabetically be selected.
 * @return string The HTML code for the listbox, to be inserted in a form.
 */
function challengebot_dropdown(string $ddname = 'bot', int|string|null $selected = -1): string
{
    // Callers pass ids straight from DB rows or forms, which are strings
    $selected = (int)($selected ?? -1);
    global $db;
    $ret = "<select name='$ddname' type='dropdown'>";
    $q =
            $db->query(
                'SELECT `u`.`userid`, `u`.`username`
                     FROM `challengebots` AS `cb`
                     INNER JOIN `users` AS `u`
                     ON `cb`.`cb_npcid` = `u`.`userid`
                     ORDER BY `u`.`username` ASC');
    if ($selected == -1)
    {
        $first = 0;
    }
    else
    {
        $first = 1;
    }
    while ($r = $db->fetch_row($q))
    {
        $ret .= "\n<option value='{$r['userid']}'";
        if ($selected == $r['userid'] || $first == 0)
        {
            $ret .= " selected='selected'";
            $first = 1;
        }
        $ret .= ">{$r['username']}</option>";
    }
    $db->free_result($q);
    $ret .= "\n</select>";
    return $ret;
}

/**
 * Constructs a drop-down listbox of all the users in federal jail in the game to let the user select one.
 * @param string $ddname The "name" attribute the &lt;select&gt; attribute should have
 * @param int $selected [optional] The <i>ID number</i> of the user who should be selected by default.<br />
 * Not specifying this or setting it to -1 makes the first user alphabetically be selected.
 * @return string The HTML code for the listbox, to be inserted in a form.
 */
function fed_user_dropdown(string $ddname = 'user', int|string|null $selected = -1): string
{
    // Callers pass ids straight from DB rows or forms, which are strings
    $selected = (int)($selected ?? -1);
    global $db;
    $ret = "<select name='$ddname' type='dropdown'>";
    $q =
            $db->query(
                'SELECT `userid`, `username`
                     FROM `users`
                     WHERE `fedjail` = 1
                     ORDER BY `username` ASC');
    if ($selected == -1)
    {
        $first = 0;
    }
    else
    {
        $first = 1;
    }
    while ($r = $db->fetch_row($q))
    {
        $ret .= "\n<option value='{$r['userid']}'";
        if ($selected == $r['userid'] || $first == 0)
        {
            $ret .= " selected='selected'";
            $first = 1;
        }
        $ret .= ">{$r['username']}</option>";
    }
    $db->free_result($q);
    $ret .= "\n</select>";
    return $ret;
}

/**
 * Constructs a drop-down listbox of all the mail banned users in the game to let the user select one.
 * @param string $ddname The "name" attribute the &lt;select&gt; attribute should have
 * @param int $selected [optional] The <i>ID number</i> of the user who should be selected by default.<br />
 * Not specifying this or setting it to -1 makes the first user alphabetically be selected.
 * @return string The HTML code for the listbox, to be inserted in a form.
 */
function mailb_user_dropdown(string $ddname = 'user', int|string|null $selected = -1): string
{
    // Callers pass ids straight from DB rows or forms, which are strings
    $selected = (int)($selected ?? -1);
    global $db;
    $ret = "<select name='$ddname' type='dropdown'>";
    $q =
            $db->query(
                'SELECT `userid`, `username`
                     FROM `users`
                     WHERE `mailban` > 0
                     ORDER BY `username` ASC');
    if ($selected == -1)
    {
        $first = 0;
    }
    else
    {
        $first = 1;
    }
    while ($r = $db->fetch_row($q))
    {
        $ret .= "\n<option value='{$r['userid']}'";
        if ($selected == $r['userid'] || $first == 0)
        {
            $ret .= " selected='selected'";
            $first = 1;
        }
        $ret .= ">{$r['username']}</option>";
    }
    $db->free_result($q);
    $ret .= "\n</select>";
    return $ret;
}

/**
 * Constructs a drop-down listbox of all the forum banned users in the game to let the user select one.
 * @param string $ddname The "name" attribute the &lt;select&gt; attribute should have
 * @param int $selected [optional] The <i>ID number</i> of the user who should be selected by default.<br />
 * Not specifying this or setting it to -1 makes the first user alphabetically be selected.
 * @return string The HTML code for the listbox, to be inserted in a form.
 */
function forumb_user_dropdown(string $ddname = 'user', int|string|null $selected = -1): string
{
    // Callers pass ids straight from DB rows or forms, which are strings
    $selected = (int)($selected ?? -1);
    global $db;
    $ret = "<select name='$ddname' type='dropdown'>";
    $q =
            $db->query(
                'SELECT `userid`, `username`
                     FROM `users`
                     WHERE `forumban` > 0
                     ORDER BY `username` ASC');
    if ($selected == -1)
    {
        $first = 0;
    }
    else
    {
        $first = 1;
    }
    while ($r = $db->fetch_row($q))
    {
        $ret .= "\n<option value='{$r['userid']}'";
        if ($selected == $r['userid'] || $first == 0)
        {
            $ret .= " selected='selected'";
            $first = 1;
        }
        $ret .= ">{$r['username']}</option>";
    }
    $db->free_result($q);
    $ret .= "\n</select>";
    return $ret;
}

/**
 * Constructs a drop-down listbox of all the jobs in the game to let the user select one.
 * @param string $ddname The "name" attribute the &lt;select&gt; attribute should have
 * @param int $selected [optional] The <i>ID number</i> of the job which should be selected by default.<br />
 * Not specifying this or setting it to -1 makes the first job alphabetically be selected.
 * @return string The HTML code for the listbox, to be inserted in a form.
 */
function job_dropdown(string $ddname = 'job', int|string|null $selected = -1): string
{
    // Callers pass ids straight from DB rows or forms, which are strings
    $selected = (int)($selected ?? -1);
    global $db;
    $ret = "<select name='$ddname' type='dropdown'>";
    $q =
            $db->query(
                'SELECT `jID`, `jNAME`
    				 FROM `jobs`
    				 ORDER BY `jNAME` ASC');
    if ($selected == -1)
    {
        $first = 0;
    }
    else
    {
        $first = 1;
    }
    while ($r = $db->fetch_row($q))
    {
        $ret .= "\n<option value='{$r['jID']}'";
        if ($selected == $r['jID'] || $first == 0)
        {
            $ret .= " selected='selected'";
            $first = 1;
        }
        $ret .= ">{$r['jNAME']}</option>";
    }
    $db->free_result($q);
    $ret .= "\n</select>";
    return $ret;
}

/**
 * Constructs a drop-down listbox of all the job ranks in the game to let the user select one.
 * @param string $ddname The "name" attribute the &lt;select&gt; attribute should have
 * @param int $selected [optional] The <i>ID number</i> of the job rank which should be selected by default.<br />
 * Not specifying this or setting it to -1 makes the first job's first job rank alphabetically be selected.
 * @return string The HTML code for the listbox, to be inserted in a form.
 */
function jobrank_dropdown(string $ddname = 'jobrank', int|string|null $selected = -1): string
{
    // Callers pass ids straight from DB rows or forms, which are strings
    $selected = (int)($selected ?? -1);
    global $db;
    $ret = "<select name='$ddname' type='dropdown'>";
    $q =
            $db->query(
                'SELECT `jrID`, `jNAME`, `jrNAME`
                     FROM `jobranks` AS `jr`
                     INNER JOIN `jobs` AS `j`
                     ON `jr`.`jrJOB` = `j`.`jID`
                     ORDER BY `j`.`jNAME` ASC, `jr`.`jrNAME` ASC');
    if ($selected == -1)
    {
        $first = 0;
    }
    else
    {
        $first = 1;
    }
    while ($r = $db->fetch_row($q))
    {
        $ret .= "\n<option value='{$r['jrID']}'";
        if ($selected == $r['jrID'] || $first == 0)
        {
            $ret .= " selected='selected'";
            $first = 1;
        }
        $ret .= ">{$r['jNAME']} - {$r['jrNAME']}</option>";
    }
    $db->free_result($q);
    $ret .= "\n</select>";
    return $ret;
}

/**
 * Constructs a drop-down listbox of all the houses in the game to let the user select one.
 * @param string $ddname The "name" attribute the &lt;select&gt; attribute should have
 * @param int $selected [optional] The <i>ID number</i> of the house which should be selected by default.<br />
 * Not specifying this or setting it to -1 makes the first house alphabetically be selected.
 * @return string The HTML code for the listbox, to be inserted in a form.
 */
function house_dropdown(string $ddname = 'house', int|string|null $selected = -1): string
{
    // Callers pass ids straight from DB rows or forms, which are strings
    $selected = (int)($selected ?? -1);
    global $db;
    $ret = "<select name='$ddname' type='dropdown'>";
    $q =
            $db->query(
                'SELECT `hID`, `hNAME`
    				 FROM houses
    				 ORDER BY `hNAME` ASC');
    if ($selected == -1)
    {
        $first = 0;
    }
    else
    {
        $first = 1;
    }
    while ($r = $db->fetch_row($q))
    {
        $ret .= "\n<option value='{$r['hID']}'";
        if ($selected == $r['hID'] || $first == 0)
        {
            $ret .= " selected='selected'";
            $first = 1;
        }
        $ret .= ">{$r['hNAME']}</option>";
    }
    $db->free_result($q);
    $ret .= "\n</select>";
    return $ret;
}

/**
 * Constructs a drop-down listbox of all the houses in the game to let the user select one.<br />
 * However, the values in the list box return the house's maximum will value instead of its ID.
 * @param string $ddname The "name" attribute the &lt;select&gt; attribute should have
 * @param int $selected [optional] The <i>ID number</i> of the house which should be selected by default.<br />
 * Not specifying this or setting it to -1 makes the first house alphabetically be selected.
 * @return string The HTML code for the listbox, to be inserted in a form.
 */
function house2_dropdown(string $ddname = 'house', int|string|null $selected = -1): string
{
    // Callers pass ids straight from DB rows or forms, which are strings
    $selected = (int)($selected ?? -1);
    global $db;
    $ret = "<select name='$ddname' type='dropdown'>";
    $q =
            $db->query(
                'SELECT `hWILL`, `hNAME`
    				 FROM houses
    				 ORDER BY `hNAME` ASC');
    if ($selected == -1)
    {
        $first = 0;
    }
    else
    {
        $first = 1;
    }
    while ($r = $db->fetch_row($q))
    {
        $ret .= "\n<option value='{$r['hWILL']}'";
        if ($selected == $r['hWILL'] || $first == 0)
        {
            $ret .= " selected='selected'";
            $first = 1;
        }
        $ret .= ">{$r['hNAME']}</option>";
    }
    $db->free_result($q);
    $ret .= "\n</select>";
    return $ret;
}

/**
 * Constructs a drop-down listbox of all the courses in the game to let the user select one.
 * @param string $ddname The "name" attribute the &lt;select&gt; attribute should have
 * @param int $selected [optional] The <i>ID number</i> of the course which should be selected by default.<br />
 * Not specifying this or setting it to -1 makes the first course alphabetically be selected.
 * @return string The HTML code for the listbox, to be inserted in a form.
 */
function course_dropdown(string $ddname = 'course', int|string|null $selected = -1): string
{
    // Callers pass ids straight from DB rows or forms, which are strings
    $selected = (int)($selected ?? -1);
    global $db;
    $ret = "<select name='$ddname' type='dropdown'>";
    $q =
            $db->query(
                'SELECT `crID`, `crNAME`
    				 FROM `courses`
    				 ORDER BY `crNAME` ASC');
    if ($selected == -1)
    {
        $first = 0;
    }
    else
    {
        $first = 1;
    }
    while ($r = $db->fetch_row($q))
    {
        $ret .= "\n<option value='{$r['crID']}'";
        if ($selected == $r['crID'] || $first == 0)
        {
            $ret .= " selected='selected'";
            $first = 1;
        }
        $ret .= ">{$r['crNAME']}</option>";
    }
    $db->free_result($q);
    $ret .= "\n</select>";
    return $ret;
}

/**
 * Constructs a drop-down listbox of all the crimes in the game to let the user select one.
 * @param string $ddname The "name" attribute the &lt;select&gt; attribute should have
 * @param int $selected [optional] The <i>ID number</i> of the crime which should be selected by default.<br />
 * Not specifying this or setting it to -1 makes the first crime alphabetically be selected.
 * @return string The HTML code for the listbox, to be inserted in a form.
 */
function crime_dropdown(string $ddname = 'crime', int|string|null $selected = -1): string
{
    // Callers pass ids straight from DB rows or forms, which are strings
    $selected = (int)($selected ?? -1);
    global $db;
    $ret = "<select name='$ddname' type='dropdown'>";
    $q =
            $db->query(
                'SELECT `crimeID`, `crimeNAME`
    				 FROM `crimes`
    				 ORDER BY `crimeNAME` ASC');
    if ($selected == -1)
    {
        $first = 0;
    }
    else
    {
        $first = 1;
    }
    while ($r = $db->fetch_row($q))
    {
        $ret .= "\n<option value='{$r['crimeID']}'";
        if ($selected == $r['crimeID'] || $first == 0)
        {
            $ret .= " selected='selected'";
            $first = 1;
        }
        $ret .= ">{$r['crimeNAME']}</option>";
    }
    $db->free_result($q);
    $ret .= "\n</select>";
    return $ret;
}

/**
 * Constructs a drop-down listbox of all the crime groups in the game to let the user select one.
 * @param string $ddname The "name" attribute the &lt;select&gt; attribute should have
 * @param int $selected [optional] The <i>ID number</i> of the crime group which should be selected by default.<br />
 * Not specifying this or setting it to -1 makes the first crime group alphabetically be selected.
 * @return string The HTML code for the listbox, to be inserted in a form.
 */
function crimegroup_dropdown(string $ddname = 'crimegroup',
                             int|string|null $selected = -1): string
{
    // Callers pass ids straight from DB rows or forms, which are strings
    $selected = (int)($selected ?? -1);
    global $db;
    $ret = "<select name='$ddname' type='dropdown'>";
    $q =
            $db->query(
                'SELECT `cgID`, `cgNAME`
    				 FROM `crimegroups`
    				 ORDER BY `cgNAME` ASC');
    if ($selected == -1)
    {
        $first = 0;
    }
    else
    {
        $first = 1;
    }
    while ($r = $db->fetch_row($q))
    {
        $ret .= "\n<option value='{$r['cgID']}'";
        if ($selected == $r['cgID'] || $first == 0)
        {
            $ret .= " selected='selected'";
            $first = 1;
        }
        $ret .= ">{$r['cgNAME']}</option>";
    }
    $db->free_result($q);
    $ret .= "\n</select>";
    return $ret;
}

/**
 * Sends a user an event, given their ID and the text.
 * @param int $userid The user ID to be sent the event
 * @param string $text The event's text. This should be fully sanitized for HTML, but not pre-escaped for database insertion.
 * @return int 1
 */
function event_add(int|string $userid, string $text): int
{
    global $db;
    // Ids often come straight from DB rows, which are strings
    $userid = (int)$userid;
    $text = $db->escape($text);
    $db->query(
            "INSERT INTO `events`
             VALUES(NULL, $userid, " . time() . ", 0, '$text')");
    $db->query(
            "UPDATE `users`
             SET `new_events` = `new_events` + 1
             WHERE `userid` = {$userid}");
    return 1;
}

/**
 * Internal function: used to see if a user is due to level up, and if so, perform that levelup.
 */
function check_level(): void
{
    global $db, $ir, $userid;
    $ir['exp_needed'] =
            (int) (($ir['level'] + 1) * ($ir['level'] + 1)
                    * ($ir['level'] + 1) * 2.2);
    if ($ir['exp'] >= $ir['exp_needed'])
    {
        $expu = $ir['exp'] - $ir['exp_needed'];
        $ir['level'] += 1;
        $ir['exp'] = $expu;
        $ir['energy'] += 2;
        $ir['brave'] += 2;
        $ir['maxenergy'] += 2;
        $ir['maxbrave'] += 2;
        $ir['hp'] += 50;
        $ir['maxhp'] += 50;
        $ir['exp_needed'] =
                (int) (($ir['level'] + 1) * ($ir['level'] + 1)
                        * ($ir['level'] + 1) * 2.2);
        $db->query(
                "UPDATE `users`
                 SET `level` = `level` + 1, exp = {$expu},
                 `energy` = `energy` + 2, `brave` = `brave` + 2,
                 `maxenergy` = `maxenergy` + 2, `maxbrave` = `maxbrave` + 2,
                 `hp` = `hp` + 50, `maxhp` = `maxhp` + 50
                 WHERE `userid` = {$userid}");
    }
}

/**
 * Get the "rank" a user has for a particular stat - if the return is n, then the user has the nth-highest value for that stat.
 * @param int|float $stat The value of the current user's stat.
 * @param string $mykey The stat to be ranked in. Must be a valid column name in the userstats table
 * @return int The user's rank in the stat
 */
function get_rank(int|float $stat, string $mykey): int
{
    global $db, $userid;
    $q =
            $db->query(
                    "SELECT count(`u`.`userid`)
                    FROM `userstats` AS `us`
                    LEFT JOIN `users` AS `u`
                    ON `us`.`userid` = `u`.`userid`
                    WHERE {$mykey} > {$stat}
                    AND `us`.`userid` != {$userid} AND `u`.`user_level` != 0");
    $result = $db->fetch_single($q) + 1;
    $db->free_result($q);
    return $result;
}

/**
 * Give a particular user a particular quantity of some item.
 * @param int $user The user ID who is to be given the item
 * @param int $itemid The item ID which is to be given
 * @param int $qty The item quantity to be given
 * @param int $notid [optional] If specified and greater than zero, prevents the item given's<br />
 * database entry combining with inventory id $notid.
 */
function item_add(int|string $user, int|string $itemid, int|string $qty, int|string $notid = 0): void
{
    global $db;
    // Ids and quantities often come straight from DB rows, which are strings
    [$user, $itemid, $qty, $notid] = [(int)$user, (int)$itemid, (int)$qty, (int)$notid];
    if ($notid > 0)
    {
        $q =
                $db->query(
                        "SELECT `inv_id`
                         FROM `inventory`
                         WHERE `inv_userid` = {$user}
                         AND `inv_itemid` = {$itemid}
                         AND `inv_id` != {$notid}
                         LIMIT 1");
    }
    else
    {
        $q =
                $db->query(
                        "SELECT `inv_id`
                         FROM `inventory`
                         WHERE `inv_userid` = {$user}
                         AND `inv_itemid` = {$itemid}
                         LIMIT 1");
    }
    if ($db->num_rows($q) > 0)
    {
        $r = $db->fetch_row($q);
        $db->query(
                "UPDATE `inventory`
                SET `inv_qty` = `inv_qty` + {$qty}
                WHERE `inv_id` = {$r['inv_id']}");
    }
    else
    {
        $db->query(
                "INSERT INTO `inventory`
                 (`inv_itemid`, `inv_userid`, `inv_qty`)
                 VALUES ({$itemid}, {$user}, {$qty})");
    }
    $db->free_result($q);
}

/**
 * Take away from a particular user a particular quantity of some item.<br />
 * Takes the whole quantity from one inventory row, or nothing at all. Each step is one
 * conditional statement, so two requests at once can't both take the same item (A8 / B7).
 * @param int $user The user ID who is to lose the item
 * @param int $itemid The item ID which is to be taken
 * @param int $qty The item quantity to be taken
 * @param int $invid [optional] If greater than zero, take it from this inventory row only
 * @return bool Whether the items were taken
 */
function item_remove(int|string $user, int|string $itemid, int|string $qty, int|string $invid = 0): bool
{
    global $db;
    [$user, $itemid, $qty, $invid] = [(int)$user, (int)$itemid, (int)$qty, (int)$invid];
    if ($qty < 1)
    {
        return false;
    }
    $where = "`inv_userid` = {$user} AND `inv_itemid` = {$itemid}"
            . (($invid > 0) ? " AND `inv_id` = {$invid}" : '');
    $db->query(
            "UPDATE `inventory`
             SET `inv_qty` = `inv_qty` - {$qty}
             WHERE {$where} AND `inv_qty` > {$qty}
             LIMIT 1");
    if ($db->affected_rows() > 0)
    {
        return true;
    }
    $db->query(
            "DELETE FROM `inventory`
             WHERE {$where} AND `inv_qty` = {$qty}
             LIMIT 1");
    return $db->affected_rows() > 0;
}

/**
 * Constructs a drop-down listbox of all the forums in the game to let the user select one.
 * @param string $ddname The "name" attribute the &lt;select&gt; attribute should have
 * @param int $selected [optional] The <i>ID number</i> of the forum which should be selected by default.<br />
 * Not specifying this or setting it to -1 makes the first forum alphabetically be selected.
 * @return string The HTML code for the listbox, to be inserted in a form.
 */
function forum_dropdown(string $ddname = 'forum', int|string|null $selected = -1): string
{
    // Callers pass ids straight from DB rows or forms, which are strings
    $selected = (int)($selected ?? -1);
    global $db;
    $ret = "<select name='$ddname' type='dropdown'>";
    $q =
            $db->query(
                'SELECT `ff_id`, `ff_name`
    				 FROM `forum_forums`
    				 ORDER BY `ff_name` ASC');
    if ($selected == -1)
    {
        $first = 0;
    }
    else
    {
        $first = 1;
    }
    while ($r = $db->fetch_row($q))
    {
        $ret .= "\n<option value='{$r['ff_id']}'";
        if ($selected == $r['ff_id'] || $first == 0)
        {
            $ret .= " selected='selected'";
            $first = 1;
        }
        $ret .= ">{$r['ff_name']}</option>";
    }
    $db->free_result($q);
    $ret .= "\n</select>";
    return $ret;
}

/**
 * Constructs a drop-down listbox of all the forums in the game, except gang forums, to let the user select one.<br />
 * @param string $ddname The "name" attribute the &lt;select&gt; attribute should have
 * @param int $selected [optional] The <i>ID number</i> of the forum which should be selected by default.<br />
 * Not specifying this or setting it to -1 makes the first forum alphabetically be selected.
 * @return string The HTML code for the listbox, to be inserted in a form.
 */
function forum2_dropdown(string $ddname = 'forum', int|string|null $selected = -1): string
{
    // Callers pass ids straight from DB rows or forms, which are strings
    $selected = (int)($selected ?? -1);
    global $db;
    $ret = "<select name='$ddname' type='dropdown'>";
    $q =
            $db->query(
                    "SELECT `ff_id`, `ff_name`
                     FROM `forum_forums`
                     WHERE `ff_auth` != 'gang'
                     ORDER BY `ff_name` ASC");
    if ($selected == -1)
    {
        $first = 0;
    }
    else
    {
        $first = 1;
    }
    while ($r = $db->fetch_row($q))
    {
        $ret .= "\n<option value='{$r['ff_id']}'";
        if ($selected == $r['ff_id'] || $first == 0)
        {
            $ret .= " selected='selected'";
            $first = 1;
        }
        $ret .= ">{$r['ff_name']}</option>";
    }
    $db->free_result($q);
    $ret .= "\n</select>";
    return $ret;
}

/**
 * Records an action by a member of staff in the central staff log.
 * @param string $text The log's text. This should be fully sanitized for HTML, but not pre-escaped for database insertion.
 */
function stafflog_add(string $text): void
{
    global $db, $ir;
    $IP = $db->escape($_SERVER['REMOTE_ADDR']);
    $text = $db->escape($text);
    $db->query(
            "INSERT INTO `stafflog`
             VALUES(NULL, {$ir['userid']}, " . time() . ", '$text', '$IP')");
}

/**
 * Request that an anti-CSRF verification code be issued for a particular form in the game.
 * @param string $formid A unique string used to identify this form to match up its submission with the right token.
 * @return string The code issued to be added to the form.
 */
function request_csrf_code(string $formid): string
{
    // Generate the token from a cryptographically secure source
    $token = bin2hex(random_bytes(16));
    // Keep the last few tokens for this form, so a second tab or the Back button still works.
    // Each token is still good for one use only, for 15 minutes.
    $tokens = $_SESSION["csrf_{$formid}"] ?? [];
    if (!is_array($tokens) || isset($tokens['token']))
    {
        $tokens = []; // older single-token sessions start fresh
    }
    $tokens[] = ['token' => $token, 'issued' => time()];
    // Taken out and put back, so the session keeps its forms in the order they were last issued
    unset($_SESSION["csrf_{$formid}"]);
    $_SESSION["csrf_{$formid}"] = array_slice($tokens, -10);
    csrf_trim_forms();
    return $token;
}

/**
 * Many forms and links have their own form id per player, topic or post (attack_<id>,
 * forums_delepost_<post>, jailbust_<id>, ...), so without a limit a long session would
 * keep collecting them. Keep the 100 forms issued most recently and drop the rest,
 * oldest first. A page with more links than that (a jail holding more than 50 players,
 * with a Bust and a Bail link each) loses the tokens of its first links.
 * @return void
 */
function csrf_trim_forms(): void
{
    $max = 100;
    $forms = [];
    foreach (array_keys($_SESSION) as $key)
    {
        if (is_string($key) && str_starts_with($key, 'csrf_'))
        {
            $forms[] = $key;
        }
    }
    foreach (array_slice($forms, 0, max(0, count($forms) - $max)) as $key)
    {
        unset($_SESSION[$key]);
    }
}

/**
 * Request that an anti-CSRF verification code be issued for a particular form in the game, and return the HTML to be placed in the form.
 * @param string $formid A unique string used to identify this form to match up its submission with the right token.
 * @return string The HTML for the code issued to be added to the form.
 */
function request_csrf_html(string $formid): string
{
    return "<input type='hidden' name='verf' value='"
            . request_csrf_code($formid) . "' />";
}

/**
 * Check the CSRF code we received against the one that was registered for the form - return false if the request shouldn't be processed...
 * @param string $formid A unique string used to identify this form to match up its submission with the right token.
 * @param string $code The code the user's form input returned.
 * @return bool Whether the user provided a valid code or not
 */
function verify_csrf_code(string $formid, string $code): bool
{
    // Lookup the token entry
    // Is there a token in existence?
    if (!isset($_SESSION["csrf_{$formid}"])
            || !is_array($_SESSION["csrf_{$formid}"]))
    {
        // Obviously verification fails
        return false;
    }
    else
    {
        $expiry = 900;
        $tokens = $_SESSION["csrf_{$formid}"];
        if (isset($tokens['token']))
        {
            $tokens = [$tokens]; // older single-token session
        }
        $verified = false;
        $keep = [];
        foreach ($tokens as $token)
        {
            if (!is_array($token) || ($token['issued'] ?? 0) + $expiry <= time())
            {
                continue; // expired
            }
            if (!$verified && hash_equals((string)$token['token'], $code))
            {
                $verified = true; // used up: not kept
                continue;
            }
            $keep[] = $token;
        }
        if ($keep)
        {
            $_SESSION["csrf_{$formid}"] = $keep;
        }
        else
        {
            unset($_SESSION["csrf_{$formid}"]); // nothing left to check against
        }
        return $verified;
    }
}

/**
 * Given a password input given by the user and their actual details,
 * determine whether the password entered was correct.
 *
 * Note that password-salt systems don't require the extra md5() on the $input.
 * This is only here to ensure backwards compatibility - that is,
 * a v2 game can be upgraded to use the password salt system without having
 * previously used it, without resetting every user's password.
 *
 * @param string $input The input password given by the user.
 * 						Should be without slashes.
 * @param string $salt 	The user's unique pass salt
 * @param string $pass	The user's encrypted password
 *
 * @return bool    true for equal, false for not (login failed etc)
 *
 */
function verify_user_password(string $input, string $salt, string $pass): bool
{
    if (is_password_hash($pass))
    {
        return password_verify($input, $pass);
    }
    // Legacy hashes from before password_hash(): salted md5, or the plain md5 of early v2 (no salt)
    $legacy = ($salt === '') ? md5($input) : encode_password($input, $salt);
    return hash_equals($pass, $legacy);
}

/**
 * Hash a password for storage. New hashes carry their own salt, so pass_salt is stored as ''.
 *
 * @param string $password The password, without slashes.
 * @return string The hash to store in users.userpass.
 */
function hash_user_password(string $password): string
{
    return password_hash($password, PASSWORD_DEFAULT);
}

/**
 * Whether a stored users.userpass value was made by password_hash() (as opposed to a legacy md5 hash).
 * @param string $pass
 * @return bool
 */
function is_password_hash(string $pass): bool
{
    return password_get_info($pass)['algoName'] !== 'unknown';
}

/**
 * Whether a stored hash should be replaced on the next successful log-in:
 * every legacy md5 hash, and password_hash() hashes made with older options.
 * @param string $pass
 * @return bool
 */
function user_password_needs_rehash(string $pass): bool
{
    return !is_password_hash($pass) || password_needs_rehash($pass, PASSWORD_DEFAULT);
}

/**
 * Given a password and a salt, encode them the legacy (md5) way.
 * Only used to check old hashes; new passwords go through hash_user_password().
 *
 * @param string $password 		The password to be encoded
 * @param string $salt			The user's unique pass salt
 * @param bool $already_md5	Whether the specified password is already
 * 								a md5 hash. This would be true for legacy
 * 								v2 passwords.
 *
 * @return string	The resulting encoded password.
 */
function encode_password(string $password, string $salt, bool $already_md5 = false): string
{
    if (!$already_md5)
    {
        $password = md5($password);
    }
    return md5($salt . $password);
}

/**
 * Generate a salt to use to secure a user's password
 * from rainbow table attacks.
 *
 * @return string	The generated salt, 8 alphanumeric characters
 */
function generate_pass_salt(): string
{
    return bin2hex(random_bytes(4));
}

/**
 * http or https, whichever the visitor used, so redirects keep the scheme the game is served on.
 * Behind a TLS-terminating proxy, X-Forwarded-Proto: https counts as https.
 * @return string
 */
function game_url_scheme(): string
{
    $is_https = (!empty($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off')
                || (isset($_SERVER['SERVER_PORT']) && (int)$_SERVER['SERVER_PORT'] === 443)
                || (!empty($_SERVER['HTTP_X_FORWARDED_PROTO']) && $_SERVER['HTTP_X_FORWARDED_PROTO'] === 'https');
    return $is_https ? 'https' : 'http';
}

/**
 * The visitor's address for the log-in throttle.
 * Behind Cloudflare or another reverse proxy every visitor arrives from the proxy's
 * addresses, so staff can name the header the proxy puts the real address in
 * (setting client_ip_header, e.g. HTTP_CF_CONNECTING_IP or HTTP_X_FORWARDED_FOR).
 * Only set it when the game really is behind that proxy, or visitors could fake it.
 * @return string
 */
function client_ip(): string
{
    global $set;
    $ip = (string)($_SERVER['REMOTE_ADDR'] ?? '');
    $header = strtoupper(trim((string)($set['client_ip_header'] ?? '')));
    if ($header !== '' && preg_match('/^HTTP_[A-Z0-9_]+$/', $header) && !empty($_SERVER[$header]))
    {
        // X-Forwarded-For can hold a list. The visitor can send one of their own, and the proxy
        // adds the address it saw at the end, so only the last entry can be trusted.
        $entries = explode(',', (string)$_SERVER[$header]);
        $candidate = trim((string)end($entries));
        if (filter_var($candidate, FILTER_VALIDATE_IP))
        {
            $ip = $candidate;
        }
    }
    return $ip;
}

/**
 * Flags for the game's session cookie. Call before every session_start():
 * HttpOnly and SameSite=Lax always, Secure when the request came over HTTPS.
 * @return void
 */
function set_session_cookie_params(): void
{
    if (session_status() !== PHP_SESSION_NONE || headers_sent())
    {
        return;
    }
    session_set_cookie_params([
        'httponly' => true,
        'samesite' => 'Lax',
        'secure' => game_url_scheme() === 'https',
    ]);
}

/**
 * Kept for code that still calls it: the game's host and folder, see game_site_address().
 * @return string
 */
function determine_game_urlbase(): string
{
    return game_site_address()[1];
}

/**
 * The game's own address for absolute links: the referral link, the gang forum link and
 * the PayPal return and notify addresses. It comes from the site_url setting (Basic
 * Settings), or, while that is empty, from the server's own name and the script's folder.
 * It never comes from the Host header a visitor sends.
 * @return array{0: string, 1: string} [scheme, host with any port and folder, no trailing slash]
 */
function game_site_address(): array
{
    global $set;
    $configured = parse_site_url((string)($set['site_url'] ?? ''));
    if ($configured !== null)
    {
        return $configured;
    }
    $scheme = game_url_scheme();
    $host = strtolower((string)($_SERVER['SERVER_NAME'] ?? ''));
    if (!preg_match('/^[a-z0-9.-]+$/', $host))
    {
        $host = 'localhost';
    }
    // Add the server's port only when it is an unusual one. Never 80 or 443: behind a proxy
    // that ends TLS the game sees https from X-Forwarded-Proto but port 80, and
    // https://host:80 is a dead address. And never when a proxy named the scheme, as the
    // port is then the proxy's way in to this server, not the one players use.
    $port = (int)($_SERVER['SERVER_PORT'] ?? 0);
    if ($port > 0 && $port !== 80 && $port !== 443
            && empty($_SERVER['HTTP_X_FORWARDED_PROTO']))
    {
        $host .= ':' . $port;
    }
    $folder = str_replace('\\', '/', dirname((string)($_SERVER['SCRIPT_NAME'] ?? '/')));
    $folder = preg_match('#^[A-Za-z0-9._~/-]*$#', $folder) ? rtrim($folder, '/') : '';
    return [$scheme, $host . $folder];
}

/**
 * Checks a site address such as https://example.com or https://example.com/game.
 * @param string $url
 * @return array{0: string, 1: string}|null [scheme, host with any port and folder], or null if it isn't one
 */
function parse_site_url(string $url): ?array
{
    if (!preg_match('#^(https?)://([A-Za-z0-9.-]+(?::[0-9]{1,5})?)(/[A-Za-z0-9._~/-]*)?$#i', trim($url), $m))
    {
        return null;
    }
    return [strtolower($m[1]), strtolower($m[2]) . rtrim($m[3] ?? '', '/')];
}

/**
 * Check to see if this request was made via XMLHttpRequest.
 * Uses variables supported by most JS frameworks.
 *
 * @return bool Whether the request was made via AJAX or not.
 **/

function is_ajax(): bool
{
    return isset($_SERVER['HTTP_X_REQUESTED_WITH'])
            && is_string($_SERVER['HTTP_X_REQUESTED_WITH'])
            && strtolower($_SERVER['HTTP_X_REQUESTED_WITH'])
                    === 'xmlhttprequest';
}

/**
 * getimagesize() for a remote https image, fetched from the public address
 * that remote_url_public_ip() checked, without following redirects, so a
 * host can't switch to a private address between the check and the fetch.
 */
function remote_image_size(string $url): array|false
{
    $ip = remote_url_public_ip($url);
    if ($ip === null)
    {
        return false;
    }
    $parts = parse_url($url);
    if (empty($parts['host']))
    {
        return false;
    }
    $path = ($parts['path'] ?? '/') . (isset($parts['query']) ? '?' . $parts['query'] : '');
    $target = str_contains($ip, ':') ? "[{$ip}]" : $ip;
    $ctx = stream_context_create([
            'http' => ['header' => 'Host: ' . $parts['host'], 'follow_location' => 0,
                    'max_redirects' => 1, 'timeout' => 5, 'ignore_errors' => false],
            'ssl' => ['peer_name' => $parts['host'], 'SNI_enabled' => true]]);
    $data = @file_get_contents("https://{$target}{$path}", false, $ctx, 0, 2097152);
    return is_string($data) ? @getimagesizefromstring($data) : false;
}

/**
 * Get the file size in bytes of a remote file, if we can.
 *
 * @param string $url	The url to the file
 *
 * @return int			The file's size in bytes, or 0 if we could
 * 						not determine its size.
 */
function get_filesize_remote(string $url): int
{
    // Retrieve headers
    if (strlen($url) < 8)
    {
        return 0; // no file
    }
    // https only, and only to a public address (no private, loopback,
    // link-local or reserved hosts), on the standard port
    if (!str_starts_with($url, 'https://') || !extension_loaded('openssl'))
    {
        return 0; // bad protocol
    }
    $ip = remote_url_public_ip($url);
    if ($ip === null)
    {
        return 0;
    }
    $port = 443;
    // Break up url
    $url_parts = explode('/', $url);
    $host = $url_parts[2];
    unset($url_parts[2]);
    unset($url_parts[1]);
    unset($url_parts[0]);
    $path = '/' . implode('/', $url_parts);
    if (str_contains($host, ':') && !str_starts_with($host, '['))
    {
        $host_parts = explode(':', $host);
        if (count($host_parts) == 2 && $host_parts[1] === '443')
        {
            $host = $host_parts[0];
        }
        else
        {
            return 0; // malformed host or another port
        }
    }
    $path = str_replace(["\r", "\n", ' '], ['', '', '%20'], $path);
    $request =
            "HEAD {$path} HTTP/1.1\r\n" . "Host: {$host}\r\n"
                    . "Connection: Close\r\n\r\n";
    // Connect to the address that was checked, not a fresh lookup of the name
    $ctx = stream_context_create(['ssl' => ['peer_name' => trim($host, '[]'), 'SNI_enabled' => true]]);
    $target = str_contains($ip, ':') ? "[{$ip}]" : $ip;
    $fh = @stream_socket_client("ssl://{$target}:{$port}", $errno, $errstr, 10,
            STREAM_CLIENT_CONNECT, $ctx);
    if ($fh === false)
    {
        return 0;
    }
    stream_set_timeout($fh, 10);
    fwrite($fh, $request);
    $headers = [];
    $total_loaded = 0;
    while (!feof($fh) && $line = fgets($fh, 1024))
    {
        if ($line == "\r\n")
        {
            break;
        }
        if (str_contains($line, ':'))
        {
            [$key, $val] = explode(':', $line, 2);
            $headers[strtolower($key)] = trim($val);
        }
        else
        {
            $headers[] = strtolower($line);
        }
        $total_loaded += strlen($line);
        if ($total_loaded > 50000)
        {
            // Stop loading garbage!
            break;
        }
    }
    fclose($fh);
    if (!isset($headers['content-length']))
    {
        return 0;
    }
    return (int) $headers['content-length'];
}

/**
 * Server-side fetch guard: the URL must be https and its host must resolve only
 * to public addresses (not private, loopback, link-local or reserved), so a
 * player-supplied image URL can't make the server reach its own network.
 *
 * @param string $url The URL a player supplied
 *
 * @return string|null The checked address to connect to, or null to refuse.
 */
function remote_url_public_ip(string $url): ?string
{
    $parts = parse_url($url);
    if (!is_array($parts) || strtolower($parts['scheme'] ?? '') !== 'https'
            || empty($parts['host']) || isset($parts['user']) || isset($parts['pass'])
            || (isset($parts['port']) && (int) $parts['port'] !== 443))
    {
        return null;
    }
    $host = trim($parts['host'], '[]');
    if (filter_var($host, FILTER_VALIDATE_IP))
    {
        $ips = [$host];
    }
    else
    {
        if (!preg_match('/^[a-z0-9.-]+$/i', $host) || ctype_digit(str_replace('.', '', $host)))
        {
            return null; // odd spellings of addresses (decimal, octal) are refused
        }
        $ips = gethostbynamel($host);
        if (!is_array($ips) || !$ips)
        {
            return null;
        }
    }
    $flags = FILTER_FLAG_NO_PRIV_RANGE | FILTER_FLAG_NO_RES_RANGE;
    if (defined('FILTER_FLAG_GLOBAL_RANGE'))
    {
        $flags |= FILTER_FLAG_GLOBAL_RANGE;
    }
    foreach ($ips as $ip)
    {
        // IPv4-mapped IPv6 (::ffff:10.0.0.1) is refused outright
        if (str_contains($ip, '.') && str_contains($ip, ':'))
        {
            return null;
        }
        if (!filter_var($ip, FILTER_VALIDATE_IP, $flags))
        {
            return null;
        }
    }
    return $ips[0];
}

/**
 * Typecasting the player data array - tasty - to set values to have the expected data types.
 * Ideally, this engine should be updated to use db abstraction from column types.
 * Note: The match() array is not an exhaustive list, simply the types found in the default bundled dbdata.sql.
 * Note: At the time of writing, there are no overlapping column types. Consider that a growing project will likely hit this "gotcha!".
 * @param array $ir
 * @return void
 */
function set_userdata_data_types(array &$ir): void
{
    global $db, $_CONFIG;
    $types_query = $db->query('SELECT COLUMN_NAME AS colName, DATA_TYPE AS dataType FROM information_schema.COLUMNS WHERE COLUMNS.TABLE_SCHEMA = \''.$_CONFIG['database'].'\' AND COLUMNS.TABLE_NAME IN (\'users\', \'userstats\', \'houses\', \'jobs\', \'jobranks\')');
    $data = [];
    while ($row = $db->fetch_row($types_query)) {
        $data[$row['colName']] = match ($row['dataType']) {
            'tinyint', 'bool' => 'bool',
            'smallint', 'int', 'bigint' => 'int',
            'varchar', 'tinytext', 'smalltext', 'text', 'longtext', 'enum' => 'string',
            'float', 'decimal' => 'float',
            default => null,
        };
    }
    foreach ($ir as $column => $value) {
        if (array_key_exists($column, $data) && $data[$column] !== null) {
            settype($ir[$column], $data[$column]);
        }
    }
}

function get_site_settings(): array
{
    global $db;
    $set = [];
    $settq = $db->query('SELECT * FROM `settings`');
    while ($r = $db->fetch_row($settq)) {
        $set[$r['conf_name']] = $r['conf_value'];
        settype($set[$r['conf_name']], $r['data_type']);
    }
    return $set;
}

/**
 * [userbox]N[/userbox] in BBCode: a link to player N's profile.
 * The BBCode engine passes the regex match, so the id is in $target[1].
 * @param array|int|string $target
 * @return string
 */
function userBox(array|int|string $target): string
{
    global $db;
    $id = (int)(is_array($target) ? ($target[1] ?? 0) : $target);
    $name = $id > 0 ? $db->fetch_single($db->query("SELECT `username` FROM `users` WHERE `userid` = {$id}")) : null;
    if (!$name)
    {
        return '[unknown user]';
    }
    return "<a href='viewuser.php?u={$id}'>" . htmlspecialchars((string)$name, ENT_QUOTES, 'UTF-8') . '</a>';
}

/**
 * @param string|array $permissions
 * @param int|null $target_id
 * @return bool
 */
function check_access(string|array $permissions, int|string|null $target_id = null): bool
{
    global $db, $userid;
    // We want an array
    if (is_string($permissions)) {
        $permissions = [$permissions];
    }
    // We're quite permissive with formats allowed in $permissions, turn them back into "true" permission format
    $permissions = array_map(function ($permission) {
        return strtolower(str_replace([' ', '-'], '_', $permission));
    }, $permissions);
    // If target_id isn't provided, use the current user
    $target_id = (int)($target_id ?? $userid);
    // Get the target's roles
    $get_user_roles = $db->query(
        'SELECT staff_role FROM users_roles WHERE userid = '.$target_id,
    );
    $target_roles = [];
    while ($role = $db->fetch_row($get_user_roles)) {
        $target_roles[] = $role['staff_role'];
    }
    // They don't have any
    if (!$target_roles) {
        return false;
    }
    // Get the corresponding role data
    $get_staff_roles = $db->query(
        'SELECT * FROM staff_roles WHERE id IN ('.implode(',', $target_roles).')',
    );
    $role_permissions = [];
    while ($row = $db->fetch_row($get_staff_roles)) {
        foreach ($row as $key => $value) {
            // id and name aren't permissions
            if (in_array($key, ['id', 'name'])) {
                continue;
            }
            // If the target has the `administrator` permission, grant all accesses
            if ($row['administrator']) {
                $value = true;
            }
            // If we've not already added it, and it's true, add it
            if (!array_key_exists($key, $role_permissions) && $value) {
                $role_permissions[] = $key;
            }
        }
    }
    // Check the given permissions against the roles' combined permissions
    $matches = array_intersect($role_permissions, $permissions);
    // No matches
    if (empty($matches)) {
        return false;
    }
    // No need to exit. Access granted!
    return true;
}

/**
 * Staff actions aimed at a player (jail, edit, delete, force logout, punishments, role changes) may
 * only touch an account with the administrator permission when the member of staff has it too.
 * @param int|string $target_id
 * @return bool true if the current user may act on this account
 */
function staff_may_act_on(int|string $target_id): bool
{
    return !check_access('administrator', (int)$target_id) || check_access('administrator');
}

/**
 * @return bool
 */
function is_staff(): bool
{
    global $db, $userid;
    $preliminary = $db->query(
        'SELECT COUNT(*) FROM users_roles WHERE staff_role > 0 AND userid = '.$userid,
    );
    return $db->fetch_single($preliminary) > 0;
}

function get_online_staff(?int $online_cutoff = null): array
{
    global $db;
    $online_cutoff ??= time() - 900;
    $q = $db->query(
        'SELECT u.userid, u.username, u.laston
        FROM users AS u
        INNER JOIN users_roles AS ur ON ur.userid = u.userid
        WHERE ur.staff_role > 0 AND u.laston > ' .$online_cutoff. '
        GROUP BY u.userid
        ORDER BY userid'
    );
    $rows = [];
    while ($r = $db->fetch_row($q)) {
        $rows[] = $r;
    }
    $db->free_result($q);
    return $rows;
}
