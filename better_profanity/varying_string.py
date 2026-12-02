# -*- coding: utf-8 -*-


class VaryingString:
    """Represents a string with varying character representations."""

    def __init__(self, string, char_map={}):
        """
        Args:
            string (str): String to generate variants of.
            char_mappings (dict): Maps characters to substitute characters.
        """
        self._original = string
        self._char_map = {k: tuple(v) for k, v in char_map.items()}

        # There is not necessarily a single length for all of this string's variants.
        # Some character substitutions may include more than one character or empty
        # substitutions.
        self._min_len = 0
        self._max_len = 0

        # Create list of all possible character combinations.
        self._char_combos = []
        for char in self._original:
            if char in char_map:
                self._char_combos.append(char_map[char])
                lens = [len(c) for c in char_map[char]]
                self._min_len += min(lens)
                self._max_len += max(lens)
            else:
                self._char_combos.append((char,))
                self._min_len += 1
                self._max_len += 1

    def __str__(self):
        return self._original

    def __eq__(self, other):
        if self is other:
            return True
        elif other.__class__ == VaryingString:
            # We have no use case for this yet.
            raise NotImplementedError
        elif other.__class__ == str:
            len_other = len(other)
            if len_other < self._min_len or len_other > self._max_len:
                return False
            # We use a list of slices instead of a single slices to account for
            # character substitutions that contain multiple characters.
            slices = [other]
            for chars in self._char_combos:
                new_slices = []
                for char in chars:
                    if not char:
                        new_slices.extend(slices)
                    len_char = len(char)
                    for sl in slices:
                        if sl[:len_char] == char:
                            new_slices.append(sl[len_char:])
                if len(new_slices) == 0:
                    return False
                slices = new_slices
            for sl in slices:
                if len(sl) == 0:
                    return True
            return False
        else:
            return False


def _build_reverse_map(char_map):
    """Map each substitute character to original characters it can represent."""
    rev_map = {}
    for orig_char, subs in char_map.items():
        for sub in subs:
            rev_map.setdefault(sub, set()).add(orig_char)
        rev_map.setdefault(orig_char, set())
    for sub, orig_chars in rev_map.items():
        if sub not in char_map:
            orig_chars.add(sub)
    return {sub: tuple(orig_chars) for sub, orig_chars in rev_map.items()}


class CensorWordset(list):
    """List of VaryingString items supporting fast trie-based string lookup."""

    def __init__(self, words=(), char_map=None):
        super().__init__(words)
        self._char_map = (
            {k: tuple(v) for k, v in char_map.items()} if char_map is not None else {}
        )
        self._is_single_char_map = all(
            len(sub) == 1 for subs in self._char_map.values() for sub in subs
        )
        self._rev_map = (
            _build_reverse_map(self._char_map) if self._is_single_char_map else {}
        )
        self._trie = {}
        self._fallback = []
        self._dirty = False
        self._rebuild()

    def _matches_char_map(self, item):
        return item._char_map == self._char_map

    def _index_item(self, item):
        if (
            self._is_single_char_map
            and isinstance(item, VaryingString)
            and self._matches_char_map(item)
        ):
            node = self._trie
            for ch in item._original:
                node = node.setdefault(ch, {})
            node[None] = True
        else:
            self._fallback.append(item)

    def _rebuild(self):
        self._trie = {}
        self._fallback = []
        for item in self:
            self._index_item(item)
        self._dirty = False

    def _trie_contains(self, other):
        nodes = [self._trie]
        rev_map = self._rev_map
        for ch in other:
            possible = rev_map.get(ch)
            next_nodes = []
            if possible is None:
                for node in nodes:
                    nxt = node.get(ch)
                    if nxt is not None:
                        next_nodes.append(nxt)
            else:
                for node in nodes:
                    for orig in possible:
                        nxt = node.get(orig)
                        if nxt is not None:
                            next_nodes.append(nxt)
            if not next_nodes:
                return False
            nodes = next_nodes
        return any(None in node for node in nodes)

    def __contains__(self, item):
        if self._dirty:
            self._rebuild()
        if type(item) is str:
            if self._is_single_char_map and self._trie_contains(item):
                return True
            return any(entry == item for entry in self._fallback)
        return super().__contains__(item)

    def append(self, item):
        super().append(item)
        if not self._dirty:
            self._index_item(item)

    def extend(self, items):
        items_list = list(items)
        super().extend(items_list)
        if not self._dirty:
            for item in items_list:
                self._index_item(item)

    def insert(self, index, item):
        super().insert(index, item)
        self._dirty = True

    def pop(self, index=-1):
        result = super().pop(index)
        self._dirty = True
        return result

    def remove(self, item):
        super().remove(item)
        self._dirty = True

    def clear(self):
        super().clear()
        self._trie = {}
        self._fallback = []
        self._dirty = False

    def __setitem__(self, index, value):
        super().__setitem__(index, value)
        self._dirty = True

    def __delitem__(self, index):
        super().__delitem__(index)
        self._dirty = True

    def __iadd__(self, items):
        self.extend(items)
        return self

    def __imul__(self, count):
        super().__imul__(count)
        self._dirty = True
        return self
